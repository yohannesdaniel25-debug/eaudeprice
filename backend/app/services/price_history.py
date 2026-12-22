"""How the lowest price of one size moved over time, for the graph on the fragrance page."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Fragrance, Listing, PriceHistory, Variant, VariantKind
from app.schemas.catalog import PriceHistoryOut, PricePoint
from app.services.catalog import DEFAULT_CURRENCY, stale_cutoff

# (when, listing id, total with shipping). None means the listing had nothing to sell.
Change = tuple[datetime, int, int | None]


def get_price_history(
    session: Session, slug: str, size_ml: Decimal, kind: VariantKind, days: int
) -> PriceHistoryOut:
    listings = session.execute(
        select(Listing.id, Listing.last_checked_at)
        .join(Listing.variant)
        .join(Variant.fragrance)
        .where(
            Fragrance.slug == slug,
            Variant.size_ml == size_ml,
            Variant.kind == kind,
            Listing.currency == DEFAULT_CURRENCY,
        )
    ).all()
    rows = session.execute(
        select(
            PriceHistory.observed_at,
            PriceHistory.listing_id,
            PriceHistory.price_cents + func.coalesce(PriceHistory.shipping_cents, 0),
            PriceHistory.in_stock,
        ).where(PriceHistory.listing_id.in_([listing_id for listing_id, _ in listings]))
    )
    changes: list[Change] = [
        (at, listing_id, total if in_stock else None) for at, listing_id, total, in_stock in rows
    ]
    # A shop we stopped checking must not hold the graph at its last known price forever.
    cutoff = stale_cutoff()
    changes += [
        (checked_at, listing_id, None) for listing_id, checked_at in listings if checked_at < cutoff
    ]
    start = datetime.now(UTC) - timedelta(days=days)
    return PriceHistoryOut(currency=DEFAULT_CURRENCY, points=lowest_over_time(changes, start))


def lowest_over_time(changes: Sequence[Change], start: datetime) -> list[PricePoint]:
    """Replay every change in time order, and note each moment the lowest price changed.

    Each point holds until the next one, so a graph draws them as steps. Changes before the
    start are replayed too, because they decide the price that the graph begins with.
    """
    current: dict[int, int] = {}
    points: list[PricePoint] = []
    # The None entries sort last at equal times, so "stopped checking" wins over a price.
    for at, listing_id, total in sorted(changes, key=lambda c: (c[0], c[2] is None)):
        if total is None:
            current.pop(listing_id, None)
        else:
            current[listing_id] = total
        point = PricePoint(at=max(at, start), total_cents=min(current.values(), default=None))
        if points and points[-1].at == point.at:
            points.pop()
        if not points or points[-1].total_cents != point.total_cents:
            points.append(point)
    return points
