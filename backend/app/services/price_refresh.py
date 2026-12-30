"""Reads every offer of one store and saves the prices.

Running this twice gives the same result as running it once, so it is always safe to repeat
after a crash. See docs/price-refresh.md for the whole picture.
"""

import logging
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from itertools import batched
from statistics import median

from sqlalchemy import Engine, delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, contains_eager, sessionmaker

from app.models import (
    Fragrance,
    Listing,
    OfferReview,
    PriceHistory,
    ReviewReason,
    ReviewStatus,
    SourceMapping,
    StoreFeed,
    Variant,
    VariantKind,
)
from app.services.catalog import stale_cutoff
from app.services.offer_matching import Match, Matcher
from app.services.refresh_schedule import mark_failure, mark_success
from app.sources.base import PriceSource, RawOffer, SourceError

logger = logging.getLogger(__name__)

BATCH_SIZE = 500
MAX_PRICE = Decimal(20_000)
# A price outside this range of the expected one is more likely a mistake than a sale.
LOWEST_BELIEVABLE = 0.3
HIGHEST_BELIEVABLE = 4
# If a store's list suddenly loses more than half of our bottles, the list is probably broken.
SMALLEST_BELIEVABLE_SHARE = 0.5
MIN_LISTINGS_TO_JUDGE = 10
LOCK_NAMESPACE = 7301  # any fixed number, so our locks cannot clash with other ones


@dataclass
class RefreshResult:
    counts: Counter[str] = field(default_factory=Counter)
    # Store product ids that belong to our bottles, whether saved or held for review.
    found: set[str] = field(default_factory=set)
    feed_updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Candidate:
    offer: RawOffer
    variant_id: int
    price_cents: int
    shipping_cents: int | None


def refresh_store(
    engine: Engine,
    sessions: sessionmaker[Session],
    store_feed_id: int,
    open_source: Callable[[], AbstractContextManager[PriceSource]],
) -> RefreshResult | None:
    """Refresh one store. None means another worker is already doing it."""
    with _only_one_at_a_time(engine, store_feed_id) as is_ours:
        if not is_ours:
            return None
        started_at = datetime.now(UTC)
        try:
            # Opened in here, so that a missing API token is also saved as this store's error.
            with open_source() as source:
                result = _read_and_save(sessions, store_feed_id, source)
            with sessions.begin() as session:
                feed = session.get_one(StoreFeed, store_feed_id)
                result.counts["gone"] = _mark_missing_as_sold_out(session, feed, result)
                mark_success(feed, started_at, result.feed_updated_at)
        except Exception as error:
            # A SourceError is written to be read. Any other message could hold private details.
            message = str(error) if isinstance(error, SourceError) else type(error).__name__
            with sessions.begin() as session:
                mark_failure(session.get_one(StoreFeed, store_feed_id), message)
            raise
        return result


@contextmanager
def _only_one_at_a_time(engine: Engine, store_feed_id: int) -> Iterator[bool]:
    """Hold a Postgres advisory lock. If this program dies, Postgres releases it by itself."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        ids = {"space": LOCK_NAMESPACE, "id": store_feed_id}
        locked = connection.scalar(text("SELECT pg_try_advisory_lock(:space, :id)"), ids)
        try:
            yield bool(locked)
        finally:
            if locked:
                connection.execute(text("SELECT pg_advisory_unlock(:space, :id)"), ids)


def load_matcher(session: Session) -> Matcher:
    return Matcher(
        session.scalars(
            select(Fragrance).join(Fragrance.brand).options(contains_eager(Fragrance.brand))
        ).all()
    )


def _read_and_save(
    sessions: sessionmaker[Session], store_feed_id: int, source: PriceSource
) -> RefreshResult:
    result = RefreshResult()
    with sessions() as session:
        matcher = load_matcher(session)
    # Each batch is saved by itself, so a crash loses one batch and not the whole store. The
    # source is read between the batches, when no transaction is open.
    for batch in batched(source.fetch_offers(), BATCH_SIZE, strict=False):
        result.counts["read"] += len(batch)
        times = [offer.updated_at for offer in batch if offer.updated_at]
        if times:
            result.feed_updated_at = max([*times, result.feed_updated_at or times[0]])
        with sessions.begin() as session:
            _save_batch(session, session.get_one(StoreFeed, store_feed_id), matcher, batch, result)
    if not result.counts["read"]:
        raise SourceError("the store's product list is empty")
    return result


def _save_batch(
    session: Session,
    feed: StoreFeed,
    matcher: Matcher,
    batch: Sequence[RawOffer],
    result: RefreshResult,
) -> None:
    usable = {offer.external_id: offer for offer in batch if _is_usable(offer)}
    candidates = _find_variants(session, feed, matcher, usable, result)
    listings = {
        listing.external_id: listing
        for listing in session.scalars(
            select(Listing).where(
                Listing.retailer_id == feed.retailer_id,
                Listing.external_id.in_([c.offer.external_id for c in candidates]),
            )
        )
    }
    approved_prices = {
        (external_id, price)
        for external_id, price in session.execute(
            select(OfferReview.external_id, OfferReview.price_cents).where(
                OfferReview.store_feed_id == feed.id,
                OfferReview.reason == ReviewReason.PRICE,
                OfferReview.status == ReviewStatus.ACCEPTED,
            )
        )
    }
    new_ones = [c for c in candidates if c.offer.external_id not in listings]
    usual_prices = _usual_prices(session, feed, new_ones)

    now = datetime.now(UTC)
    saved = []
    for c in candidates:
        external_id = c.offer.external_id
        result.found.add(external_id)
        listing = listings.get(external_id)
        if listing and listing.currency == c.offer.currency:
            expected: float | None = listing.current_price_cents
        else:
            expected = usual_prices.get((c.variant_id, c.offer.currency))
        if (
            expected
            and not expected * LOWEST_BELIEVABLE <= c.price_cents <= expected * HIGHEST_BELIEVABLE
            and (external_id, c.price_cents) not in approved_prices
        ):
            detail = f"${c.price_cents / 100:.2f}, but about ${expected / 100:.2f} was expected"
            _hold(session, feed, c.offer, c.variant_id, c.price_cents, ReviewReason.PRICE, detail)
            result.counts["held"] += 1
            continue
        if _save(session, feed, listing, c, now):
            result.counts["changed"] += 1
        result.counts["saved"] += 1
        saved.append(external_id)

    # These offers are fine now, so nobody has to look at their old price warning.
    session.execute(
        delete(OfferReview).where(
            OfferReview.store_feed_id == feed.id,
            OfferReview.reason == ReviewReason.PRICE,
            OfferReview.status == ReviewStatus.PENDING,
            OfferReview.external_id.in_(saved),
        )
    )


def _is_usable(offer: RawOffer) -> bool:
    """One broken row in a feed must not stop the thousands of good ones."""
    return (
        offer.is_new
        and 0 < len(offer.external_id) <= 200
        and offer.url.lower().startswith(("https://", "http://"))
        and offer.price.is_finite()
        and Decimal("0.01") <= offer.price <= MAX_PRICE
        and (offer.shipping is None or 0 <= offer.shipping <= MAX_PRICE)
        and len(offer.currency) == 3
        and offer.currency.isascii()
        and offer.currency.isupper()
    )


def _find_variants(
    session: Session,
    feed: StoreFeed,
    matcher: Matcher,
    offers: dict[str, RawOffer],
    result: RefreshResult,
) -> list[Candidate]:
    """Decide which bottle each offer is. What a person decided before always wins."""
    store_key = mapping_source(feed)
    gtins = {offer.gtin for offer in offers.values() if offer.gtin}
    decided = {
        (source, external_id): variant_id
        for source, external_id, variant_id in session.execute(
            select(SourceMapping.source, SourceMapping.external_id, SourceMapping.variant_id).where(
                ((SourceMapping.source == store_key) & SourceMapping.external_id.in_(offers))
                | ((SourceMapping.source == "gtin") & SourceMapping.external_id.in_(gtins)),
                SourceMapping.variant_id.is_not(None),
            )
        )
    }
    matches: dict[str, Match] = {}
    variants: dict[str, int] = {}
    for external_id, offer in offers.items():
        known = decided.get((store_key, external_id)) or decided.get(("gtin", offer.gtin or ""))
        if known:
            variants[external_id] = known
        elif match := matcher.match(offer.title, offer.brand):
            matches[external_id] = match
        else:
            result.counts["not ours"] += 1

    ids = _get_or_add_variants(session, matches.values())
    candidates = []
    for external_id, offer in offers.items():
        price, shipping = to_cents(offer.price), None
        if offer.shipping is not None:
            shipping = to_cents(offer.shipping)
        if external_id in variants:
            candidates.append(Candidate(offer, variants[external_id], price, shipping))
        elif external_id in matches:
            match = matches[external_id]
            variant_id = ids[(match.fragrance_id, match.size_ml, match.kind)]
            if match.doubt:
                _hold(session, feed, offer, variant_id, price, ReviewReason.MATCH, match.doubt)
                result.counts["held"] += 1
            else:
                candidates.append(Candidate(offer, variant_id, price, shipping))
    return candidates


def mapping_source(feed: StoreFeed) -> str:
    return f"{feed.source}:{feed.source_store_id}"[:50]


def to_cents(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal(1)))


def _get_or_add_variants(
    session: Session, matches: Collection[Match]
) -> dict[tuple[int, Decimal, VariantKind], int]:
    """The catalog knows the common sizes. Stores also sell others, so add those when seen."""
    if not matches:
        return {}
    keys = {(m.fragrance_id, m.size_ml, m.kind) for m in matches}
    session.execute(
        insert(Variant)
        .values([{"fragrance_id": f, "size_ml": s, "kind": k} for f, s, k in sorted(keys)])
        .on_conflict_do_nothing()
    )
    rows = session.scalars(select(Variant).where(Variant.fragrance_id.in_({k[0] for k in keys})))
    return {(v.fragrance_id, v.size_ml, v.kind): v.id for v in rows}


def _usual_prices(
    session: Session, feed: StoreFeed, candidates: Sequence[Candidate]
) -> dict[tuple[int, str], float]:
    """What other stores ask for the same bottles. A new listing has no past price to check."""
    prices: dict[tuple[int, str], list[int]] = {}
    for variant_id, currency, price in session.execute(
        select(Listing.variant_id, Listing.currency, Listing.current_price_cents).where(
            Listing.variant_id.in_({c.variant_id for c in candidates}),
            Listing.retailer_id != feed.retailer_id,
            Listing.last_checked_at >= stale_cutoff(),
        )
    ):
        prices.setdefault((variant_id, currency), []).append(price)
    return {key: median(values) for key, values in prices.items()}


def _save(
    session: Session, feed: StoreFeed, listing: Listing | None, c: Candidate, now: datetime
) -> bool:
    """Update the current price, and add to the history only if something changed."""
    new = (c.price_cents, c.shipping_cents, c.offer.in_stock)
    old = None
    if listing is None:
        listing = Listing(retailer_id=feed.retailer_id, external_id=c.offer.external_id)
        session.add(listing)
    else:
        old = (listing.current_price_cents, listing.shipping_cents, listing.in_stock)
    listing.variant_id = c.variant_id
    listing.url = c.offer.url
    listing.currency = c.offer.currency
    listing.current_price_cents, listing.shipping_cents, listing.in_stock = new
    listing.last_checked_at = now
    if new == old:
        return False
    session.flush()  # A new listing gets its id here.
    session.add(_history_row(listing, now))
    return True


def _history_row(listing: Listing, now: datetime) -> PriceHistory:
    return PriceHistory(
        listing_id=listing.id,
        price_cents=listing.current_price_cents,
        shipping_cents=listing.shipping_cents,
        in_stock=listing.in_stock,
        observed_at=now,
    )


def _hold(
    session: Session,
    feed: StoreFeed,
    offer: RawOffer,
    variant_id: int,
    price_cents: int,
    reason: ReviewReason,
    detail: str,
) -> None:
    """Put an offer on the review list. An answer that was already given is kept."""
    values = {
        "variant_id": variant_id,
        "title": offer.title,
        "url": offer.url,
        "gtin": offer.gtin,
        "price_cents": price_cents,
        "detail": detail,
    }
    # Accepting $20 says nothing about $5, so a new strange price has to be asked again.
    still_open = OfferReview.status == ReviewStatus.PENDING
    if reason == ReviewReason.PRICE:
        still_open |= OfferReview.price_cents != price_cents
    session.execute(
        insert(OfferReview)
        .values(store_feed_id=feed.id, external_id=offer.external_id, reason=reason, **values)
        .on_conflict_do_update(
            index_elements=["store_feed_id", "external_id", "reason"],
            set_={**values, "status": ReviewStatus.PENDING},
            where=still_open,
        )
    )


def _mark_missing_as_sold_out(session: Session, feed: StoreFeed, result: RefreshResult) -> int:
    """A bottle that left the store's list can no longer be bought there.

    last_checked_at stays as it was, so the store also disappears from the page after a while.
    """
    on_sale = session.scalars(
        select(Listing).where(
            Listing.retailer_id == feed.retailer_id,
            Listing.in_stock,
            Listing.last_checked_at >= stale_cutoff(),
        )
    ).all()
    missing = [listing for listing in on_sale if listing.external_id not in result.found]
    still_there = len(on_sale) - len(missing)
    if (
        len(on_sale) >= MIN_LISTINGS_TO_JUDGE
        and still_there < len(on_sale) * SMALLEST_BELIEVABLE_SHARE
    ):
        raise SourceError(
            f"only {still_there} of {len(on_sale)} known bottles are still in the store's list, "
            "so the list looks incomplete"
        )
    now = datetime.now(UTC)
    for listing in missing:
        listing.in_stock = False
        session.add(_history_row(listing, now))
    return len(missing)
