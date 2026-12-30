from collections.abc import Iterable, Iterator
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Concentration,
    Listing,
    OfferReview,
    PriceHistory,
    Retailer,
    ReviewReason,
    ReviewStatus,
    SourceMapping,
    StoreFeed,
)
from app.prices import add_store, decide, print_reviews, print_status
from app.services.price_refresh import LOCK_NAMESPACE, RefreshResult, refresh_store
from app.services.refresh_schedule import GIVE_UP_AFTER, next_slot, queue_due_stores
from app.sources.base import RawOffer, SourceError
from tests.factories import add_fragrance, add_offer

SAUVAGE = RawOffer(
    external_id="fx-1",
    title="Sauvage by Christian Dior EDT Spray 3.4 oz",
    brand="Christian Dior",
    url="https://shop.example/sauvage",
    price=Decimal("79.05"),
    currency="USD",
    in_stock=True,
    shipping=Decimal("5.95"),
    updated_at=datetime(2026, 12, 28, 6, tzinfo=UTC),
)


class FakeStore:
    def __init__(self, *offers: RawOffer, breaks: Exception | None = None) -> None:
        self.offers, self.breaks = offers, breaks

    def fetch_offers(self) -> Iterable[RawOffer]:
        yield from self.offers
        if self.breaks:
            raise self.breaks


class Shop:
    """A store with a refresh function that uses the test's own transaction."""

    def __init__(self, engine: Engine, session: Session, name: str = "Test Shop") -> None:
        self.engine, self.session = engine, session
        self.sessions = sessionmaker(
            session.connection(),
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        slug = name.lower().replace(" ", "")
        self.feed = StoreFeed(
            retailer=Retailer(name=name, domain=f"{slug}.example"),
            source="fake",
            source_store_id=slug,
        )
        session.add(self.feed)
        session.flush()

    def refresh(self, *offers: RawOffer, breaks: Exception | None = None) -> RefreshResult | None:
        self.session.flush()
        try:
            return refresh_store(
                self.engine,
                self.sessions,
                self.feed.id,
                lambda: nullcontext(FakeStore(*offers, breaks=breaks)),
            )
        finally:
            self.session.expire_all()

    def listings(self) -> list[Listing]:
        return list(
            self.session.scalars(
                select(Listing)
                .where(Listing.retailer_id == self.feed.retailer_id)
                .order_by(Listing.external_id)
            )
        )

    def history(self) -> list[tuple[int, int | None, bool]]:
        rows = self.session.execute(
            select(PriceHistory.price_cents, PriceHistory.shipping_cents, PriceHistory.in_stock)
            .join(Listing, Listing.id == PriceHistory.listing_id)
            .where(Listing.retailer_id == self.feed.retailer_id)
            .order_by(PriceHistory.id)
        )
        return [(price, shipping, in_stock) for price, shipping, in_stock in rows]

    def reviews(self) -> list[OfferReview]:
        return list(
            self.session.scalars(
                select(OfferReview).where(OfferReview.store_feed_id == self.feed.id)
            )
        )


@pytest.fixture
def shop(engine: Engine, session: Session) -> Iterator[Shop]:
    add_fragrance(session, "Dior", "Sauvage", Concentration.EDT)
    yield Shop(engine, session)


def test_a_price_reaches_the_website(shop: Shop, client: TestClient) -> None:
    result = shop.refresh(SAUVAGE, replace(SAUVAGE, external_id="x", title="Unknown Scent 1 oz"))

    assert result is not None
    assert result.counts == {"read": 2, "not ours": 1, "saved": 1, "changed": 1, "gone": 0}
    offer = client.get("/api/v1/fragrances/dior-sauvage-edt").json()["offers"][0]
    assert offer["retailer"] == "Test Shop"
    assert (offer["price_cents"], offer["shipping_cents"], offer["size_ml"]) == (7905, 595, 100)
    assert shop.feed.last_success_at is not None
    assert shop.feed.feed_updated_at == SAUVAGE.updated_at


def test_running_twice_changes_nothing_but_the_time(shop: Shop) -> None:
    shop.refresh(SAUVAGE)
    first_check = shop.listings()[0].last_checked_at
    shop.refresh(SAUVAGE)

    assert len(shop.listings()) == 1
    assert shop.listings()[0].last_checked_at > first_check
    assert shop.history() == [(7905, 595, True)]


def test_history_grows_when_price_shipping_or_stock_changes(shop: Shop) -> None:
    shop.refresh(SAUVAGE)
    shop.refresh(replace(SAUVAGE, price=Decimal(75)))
    shop.refresh(replace(SAUVAGE, price=Decimal(75), shipping=None))
    shop.refresh(replace(SAUVAGE, price=Decimal(75), shipping=None, in_stock=False))

    assert shop.history() == [
        (7905, 595, True),
        (7500, 595, True),
        (7500, None, True),
        (7500, None, False),
    ]


def test_a_product_that_left_the_list_is_sold_out(shop: Shop) -> None:
    other = replace(SAUVAGE, external_id="fx-2", title="Dior Sauvage EDT 2 oz")
    shop.refresh(SAUVAGE, other)
    shop.refresh(SAUVAGE)

    assert [listing.in_stock for listing in shop.listings()] == [True, False]


def test_a_strange_price_waits_for_a_person(shop: Shop) -> None:
    typo = replace(SAUVAGE, price=Decimal("7.90"))
    shop.refresh(SAUVAGE)
    shop.refresh(typo)

    listing = shop.listings()[0]
    assert (listing.current_price_cents, listing.in_stock) == (7905, True)
    [review] = shop.reviews()
    assert review.detail == "$7.90, but about $79.05 was expected"

    decide(shop.session, review.id, ReviewStatus.ACCEPTED)
    shop.refresh(typo)
    assert shop.listings()[0].current_price_cents == 790

    # The answer was for $7.90 only. Another strange price must be asked again.
    shop.refresh(replace(SAUVAGE, price=Decimal("0.79")))
    assert shop.listings()[0].current_price_cents == 790
    assert shop.reviews()[0].status == ReviewStatus.PENDING

    shop.refresh(typo)
    assert shop.reviews() == []


def test_a_new_listing_is_compared_with_other_stores(shop: Shop, session: Session) -> None:
    fragrance = add_fragrance(session, "Creed", "Aventus")
    add_offer(session, fragrance, price_cents=30000)
    shop.refresh(
        replace(SAUVAGE, title="Creed Aventus EDP 100 ml", brand="Creed", price=Decimal(20))
    )

    assert shop.listings() == []
    assert shop.reviews()[0].reason == ReviewReason.PRICE


def test_an_unsure_match_is_asked_once_for_all_stores(
    shop: Shop, engine: Engine, session: Session
) -> None:
    unclear = replace(SAUVAGE, title="Dior Sauvage 3.4 oz", gtin="03348901250146")
    shop.refresh(unclear)
    assert shop.listings() == []

    [review] = shop.reviews()
    decide(session, review.id, ReviewStatus.ACCEPTED)
    shop.refresh(unclear)
    assert len(shop.listings()) == 1

    # Another store writes it even worse, but the barcode is the same.
    other = Shop(engine, session, "Other Shop")
    other.refresh(replace(unclear, external_id="77", title="CD SAUV T/S"))
    assert other.listings()[0].variant_id == shop.listings()[0].variant_id
    assert session.scalar(select(func.count()).select_from(SourceMapping)) == 2


def test_a_rejected_match_stays_rejected(shop: Shop) -> None:
    unclear = replace(SAUVAGE, title="Dior Sauvage 3.4 oz")
    shop.refresh(unclear)
    decide(shop.session, shop.reviews()[0].id, ReviewStatus.REJECTED)
    shop.refresh(unclear)

    assert shop.listings() == []
    assert shop.reviews()[0].status == ReviewStatus.REJECTED


@pytest.mark.parametrize(
    "broken",
    [
        replace(SAUVAGE, external_id="b", price=Decimal(0)),
        replace(SAUVAGE, external_id="b", price=Decimal("NaN")),
        replace(SAUVAGE, external_id="b", price=Decimal("0.001")),
        replace(SAUVAGE, external_id="b", shipping=Decimal(-1)),
        replace(SAUVAGE, external_id="b", url="javascript:alert(1)"),
        replace(SAUVAGE, external_id="b", currency="usd"),
        replace(SAUVAGE, external_id="b" * 201),
        replace(SAUVAGE, external_id="b", is_new=False),
    ],
)
def test_one_broken_row_does_not_stop_the_others(shop: Shop, broken: RawOffer) -> None:
    shop.refresh(broken, SAUVAGE)
    assert [listing.external_id for listing in shop.listings()] == ["fx-1"]


def test_a_store_that_fails_halfway_keeps_its_prices_and_retries_soon(shop: Shop) -> None:
    other = replace(SAUVAGE, external_id="fx-2", title="Dior Sauvage EDT 2 oz")
    shop.refresh(SAUVAGE, other)

    for failures, minutes in ((1, 5), (2, 10), (3, 20), (4, 40), (5, 60), (6, 60)):
        with pytest.raises(SourceError):
            shop.refresh(SAUVAGE, breaks=SourceError("HTTP 503"))
        assert shop.feed.failures_in_a_row == failures
        wait = shop.feed.next_run_at - datetime.now(UTC)
        assert wait == pytest.approx(timedelta(minutes=minutes), abs=timedelta(seconds=5))

    assert shop.feed.last_error == "HTTP 503"
    assert all(listing.in_stock for listing in shop.listings())

    shop.refresh(SAUVAGE, other)
    assert (shop.feed.last_error, shop.feed.failures_in_a_row) == (None, 0)


def test_an_unexpected_error_does_not_save_its_details(shop: Shop) -> None:
    with pytest.raises(RuntimeError):
        shop.refresh(breaks=RuntimeError("token=secret"))
    assert shop.feed.last_error == "RuntimeError"


def test_an_empty_or_shrunken_list_does_not_empty_the_site(shop: Shop) -> None:
    offers = [
        replace(SAUVAGE, external_id=str(n), title=f"Dior Sauvage EDT {n} ml")
        for n in range(10, 30)
    ]
    shop.refresh(*offers)
    with pytest.raises(SourceError, match="empty"):
        shop.refresh()
    with pytest.raises(SourceError, match="only 5 of 20"):
        shop.refresh(*offers[:5])

    assert all(listing.in_stock for listing in shop.listings())


def test_one_store_is_never_refreshed_twice_at_once(shop: Shop, engine: Engine) -> None:
    ids = {"space": LOCK_NAMESPACE, "id": shop.feed.id}
    with engine.connect() as other_worker:
        other_worker.execute(text("SELECT pg_advisory_lock(:space, :id)"), ids)
        assert shop.refresh(SAUVAGE) is None
        # Closing for real, as a crash would, lets go of the lock.
        other_worker.invalidate()
    assert shop.refresh(SAUVAGE) is not None


def test_due_stores_are_queued_once_and_again_after_a_crash(shop: Shop, session: Session) -> None:
    now = datetime.now(UTC) + timedelta(seconds=1)
    queued: list[int] = []

    assert queue_due_stores(session, queued.append, now) == 1
    assert queue_due_stores(session, queued.append, now + timedelta(minutes=1)) == 0
    # Nothing came back, so the worker must have died.
    assert queue_due_stores(session, queued.append, now + GIVE_UP_AFTER) == 1

    shop.feed.enabled = False
    session.flush()
    assert queue_due_stores(session, queued.append, now + timedelta(days=1)) == 0
    assert queued == [shop.feed.id] * 2


@pytest.mark.parametrize("interval", [60, 120])
def test_fifteen_stores_are_spread_over_the_interval(interval: int) -> None:
    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    slots = sorted(next_slot(store, interval, now) for store in range(1, 16))
    gaps = [b - a for a, b in zip(slots, slots[1:], strict=False)]

    assert all(now < slot <= now + timedelta(minutes=interval) for slot in slots)
    # A perfect spread would leave interval / 15 between two stores.
    assert min(gaps) > timedelta(minutes=interval) / 15 / 2
    # A store keeps its own minute from one hour to the next.
    first = next_slot(1, interval, now)
    assert next_slot(1, interval, first) - first == timedelta(minutes=interval)


def test_status_and_review_lists_show_what_needs_attention(
    shop: Shop, capsys: pytest.CaptureFixture[str]
) -> None:
    shop.refresh(SAUVAGE, replace(SAUVAGE, external_id="u", title="Dior Sauvage 3.4 oz"))
    with pytest.raises(SourceError):
        shop.refresh(breaks=SourceError("HTTP 503"))

    print_status(shop.session)
    status = capsys.readouterr().out
    assert "Test Shop (every 60 minutes)" in status
    assert "to review      1" in status
    assert "HTTP 503 (1 in a row)" in status

    print_reviews(shop.session)
    reviews = capsys.readouterr().out
    assert "Test Shop: Dior Sauvage 3.4 oz" in reviews
    assert "the title does not say EDT, EDP or parfum" in reviews


def test_adding_a_store_again_updates_it(session: Session) -> None:
    first = add_store(session, "FragranceX", "fragrancex.com", "cj", "1", 60)
    second = add_store(session, "FragranceX", "fragrancex.com", "cj", "2", 120)
    assert first.id == second.id
    assert (second.source_store_id, second.interval_minutes) == ("2", 120)
