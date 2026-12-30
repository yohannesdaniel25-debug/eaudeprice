"""Manage the stores whose prices are refreshed.

python -m app.prices add FragranceX fragrancex.com --source cj --store-id 1234567
python -m app.prices preview FragranceX     try the first products, without saving anything
python -m app.prices refresh FragranceX     refresh now instead of waiting for its turn
python -m app.prices status                 when each store ran, and what went wrong
python -m app.prices reviews                offers that wait for a decision
python -m app.prices accept 12              or: reject 12
"""

import argparse
import sys
from collections import Counter
from itertools import islice

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.db import get_engine, get_session_factory
from app.models import (
    Fragrance,
    OfferReview,
    Retailer,
    ReviewReason,
    ReviewStatus,
    SourceMapping,
    StoreFeed,
    Variant,
)
from app.services.price_refresh import load_matcher, mapping_source, refresh_store
from app.sources.base import SourceError
from app.sources.registry import BUILDERS, open_source

PREVIEW_SIZE = 1000


def add_store(
    session: Session, name: str, domain: str, source: str, store_id: str, minutes: int
) -> StoreFeed:
    retailer = session.scalar(select(Retailer).where(Retailer.domain == domain))
    if retailer is None:
        retailer = Retailer(name=name, domain=domain)
        session.add(retailer)
        session.flush()
    feed = session.scalar(select(StoreFeed).where(StoreFeed.retailer_id == retailer.id))
    if feed is None:
        feed = StoreFeed(retailer_id=retailer.id)
        session.add(feed)
    feed.source, feed.source_store_id, feed.interval_minutes = source, store_id, minutes
    session.flush()
    return feed


def decide(session: Session, review_id: int, status: ReviewStatus) -> OfferReview:
    review = session.get(OfferReview, review_id)
    if review is None:
        sys.exit(f"There is no review {review_id}")
    review.status = status
    if status == ReviewStatus.ACCEPTED and review.reason == ReviewReason.MATCH:
        # Remember the bottle by the store's own id, and by barcode for all the other stores.
        keys = [(mapping_source(review.store_feed), review.external_id)]
        if review.gtin:
            keys.append(("gtin", review.gtin))
        session.execute(
            insert(SourceMapping)
            .values(
                [
                    {"source": source, "external_id": key, "variant_id": review.variant_id}
                    for source, key in keys
                ]
            )
            .on_conflict_do_nothing()
        )
    return review


def preview(session: Session, feed: StoreFeed) -> None:
    matcher = load_matcher(session)
    names = {f.id: f"{f.brand.name} {f.name} {f.concentration}" for f in matcher.fragrances}
    counts: Counter[str] = Counter()
    with open_source(feed.source, feed.source_store_id) as source:
        for offer in islice(source.fetch_offers(), PREVIEW_SIZE):
            match = matcher.match(offer.title, offer.brand)
            result = "not ours" if match is None else "unsure" if match.doubt else "matched"
            counts[result] += 1
            if match:
                print(f"{result:8} {offer.price:>8} {offer.currency}  {offer.title}")
                print(f"{'':22} -> {names[match.fragrance_id]} {match.size_ml} ml {match.kind}")
    print(dict(counts))


def print_status(session: Session) -> None:
    waiting = {
        feed_id: count
        for feed_id, count in session.execute(
            select(OfferReview.store_feed_id, func.count())
            .where(OfferReview.status == ReviewStatus.PENDING)
            .group_by(OfferReview.store_feed_id)
        )
    }
    for feed in session.scalars(
        select(StoreFeed).options(joinedload(StoreFeed.retailer)).order_by(StoreFeed.id)
    ):
        print(f"{feed.retailer.name} (every {feed.interval_minutes} minutes)")
        print(f"  last success   {_time(feed.last_success_at)}")
        print(f"  store updated  {_time(feed.feed_updated_at)}")
        print(f"  next run       {_time(feed.next_run_at) if feed.enabled else 'turned off'}")
        print(f"  to review      {waiting.get(feed.id, 0)}")
        if feed.last_error:
            print(f"  ERROR          {feed.last_error} ({feed.failures_in_a_row} in a row)")


def print_reviews(session: Session) -> None:
    query = (
        select(OfferReview)
        .where(OfferReview.status == ReviewStatus.PENDING)
        .options(
            joinedload(OfferReview.store_feed).joinedload(StoreFeed.retailer),
            joinedload(OfferReview.variant)
            .joinedload(Variant.fragrance)
            .joinedload(Fragrance.brand),
        )
        .order_by(OfferReview.id)
    )
    for review in session.scalars(query):
        bottle = review.variant
        ours = f"{bottle.fragrance.brand.name} {bottle.fragrance.name}"
        print(f"{review.id}  {review.store_feed.retailer.name}: {review.title}")
        print(
            f"   is it  {ours} {bottle.fragrance.concentration} {bottle.size_ml} ml {bottle.kind}"
        )
        print(f"   price  ${review.price_cents / 100:.2f}")
        print(f"   why    {review.detail}")


def _time(value: object) -> str:
    return f"{value:%Y-%m-%d %H:%M} UTC" if value else "never"


def _find(session: Session, name: str) -> StoreFeed:
    feed = session.scalar(
        select(StoreFeed).join(StoreFeed.retailer).where(func.lower(Retailer.name) == name.lower())
    )
    if feed is None:
        sys.exit(f"There is no store called {name}. See: python -m app.prices status")
    return feed


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m app.prices",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("name")
    add.add_argument("domain")
    add.add_argument("--source", choices=sorted(BUILDERS), required=True)
    add.add_argument("--store-id", required=True, help="the store's id inside the source")
    add.add_argument("--every", type=int, default=60, metavar="MINUTES", help="30 to 1440")
    for command in ("preview", "refresh"):
        commands.add_parser(command).add_argument("name")
    commands.add_parser("status")
    commands.add_parser("reviews")
    for command in ("accept", "reject"):
        commands.add_parser(command).add_argument("id", type=int)
    args = parser.parse_args()
    if args.command == "add" and not 30 <= args.every <= 1440:
        parser.error("--every must be between 30 and 1440 minutes")

    sessions = get_session_factory()
    try:
        with sessions.begin() as session:
            match args.command:
                case "add":
                    add_store(
                        session, args.name, args.domain, args.source, args.store_id, args.every
                    )
                    print(f"{args.name} will be refreshed every {args.every} minutes")
                case "preview":
                    preview(session, _find(session, args.name))
                case "status":
                    print_status(session)
                case "reviews":
                    print_reviews(session)
                case "accept" | "reject":
                    decide(session, args.id, ReviewStatus(f"{args.command}ed"))
                    print("Saved. It takes effect at the store's next refresh.")
                case "refresh":
                    feed = _find(session, args.name)
        if args.command == "refresh":
            result = refresh_store(
                get_engine(),
                sessions,
                feed.id,
                lambda: open_source(feed.source, feed.source_store_id),
            )
            print(dict(result.counts) if result else "It is already being refreshed")
    except SourceError as error:
        sys.exit(f"Failed: {error}")


if __name__ == "__main__":
    main()
