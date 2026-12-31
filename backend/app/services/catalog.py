"""Catalog reads. The API routes stay thin and call these functions."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.config import get_settings
from app.models import (
    Brand,
    Fragrance,
    Gender,
    Listing,
    Retailer,
    Variant,
    VariantKind,
)
from app.schemas.catalog import (
    BestPriceOut,
    BrandOut,
    FragranceDetail,
    FragranceSummary,
    LineOut,
    OfferOut,
    Page,
)

# Prices in different currencies cannot be ranked against each other without exchange
# rates, so every comparison stays inside one currency for now.
DEFAULT_CURRENCY = "USD"

# Shipping is left out on purpose. It depends on where the buyer lives, which we do not know.
price_cents = Listing.current_price_cents
price_per_ml = price_cents / Variant.size_ml


class FragranceSort(StrEnum):
    NAME = "name"
    NEWEST = "newest"


def list_fragrances(
    session: Session,
    *,
    q: str | None = None,
    brand: str | None = None,
    gender: Gender | None = None,
    sort: FragranceSort = FragranceSort.NAME,
    limit: int = 24,
    offset: int = 0,
) -> Page[FragranceSummary]:
    query = select(Fragrance).join(Fragrance.brand)
    # Every word must appear in the name or the brand, so "dior sauvage" finds Sauvage by Dior.
    # autoescape makes % and _ match themselves instead of acting as wildcards.
    for word in (q or "").split():
        query = query.where(
            or_(
                Fragrance.name.icontains(word, autoescape=True),
                Brand.name.icontains(word, autoescape=True),
            )
        )
    if brand:
        query = query.where(Brand.slug == brand)
    if gender:
        query = query.where(Fragrance.gender == gender)

    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    # The id is a tie breaker. Without it, rows with equal names could repeat across pages.
    order = {
        FragranceSort.NAME: (Fragrance.name, Fragrance.id),
        FragranceSort.NEWEST: (Fragrance.release_year.desc().nulls_last(), Fragrance.id),
    }[sort]
    fragrances = session.scalars(
        query.options(contains_eager(Fragrance.brand), joinedload(Fragrance.line))
        .order_by(*order)
        .limit(limit)
        .offset(offset)
    ).all()

    best = best_prices(session, [f.id for f in fragrances])
    return Page(
        items=[to_summary(f, best.get(f.id)) for f in fragrances],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_fragrance(session: Session, slug: str) -> FragranceDetail | None:
    fragrance = session.scalar(
        select(Fragrance)
        .join(Fragrance.brand)
        .where(Fragrance.slug == slug)
        .options(contains_eager(Fragrance.brand), joinedload(Fragrance.line))
    )
    if fragrance is None:
        return None

    summary = to_summary(fragrance, best_prices(session, [fragrance.id]).get(fragrance.id))
    return FragranceDetail(
        **summary.model_dump(),
        offers=list_offers(session, fragrance.id),
        parfumo_url=fragrance.parfumo_url,
    )


def list_offers(session: Session, fragrance_id: int) -> list[OfferOut]:
    """Every recently checked offer: in stock first, then cheapest per ml.

    Within one size, cheapest per ml and lowest price are the same order.
    """
    rows = session.execute(
        select(Listing, Variant, Retailer.name, price_per_ml)
        .join(Listing.variant)
        .join(Listing.retailer)
        .where(
            Variant.fragrance_id == fragrance_id,
            Listing.currency == DEFAULT_CURRENCY,
            Listing.last_checked_at >= stale_cutoff(),
        )
        .order_by(Listing.in_stock.desc(), price_per_ml, Listing.id)
    )
    return [
        OfferOut(
            id=f"listing-{listing.id}",
            retailer=retailer,
            url=listing.url,
            size_ml=float(variant.size_ml),
            kind=variant.kind,
            price_cents=listing.current_price_cents,
            price_per_ml_cents=round(float(per_ml), 2),
            currency=listing.currency,
            in_stock=listing.in_stock,
            last_checked_at=listing.last_checked_at,
        )
        for listing, variant, retailer, per_ml in rows
    ]


def best_prices(session: Session, fragrance_ids: Sequence[int]) -> dict[int, BestPriceOut]:
    """Best price for many fragrances in one query.

    Asking once per fragrance would be the "N+1 queries" problem: 24 cards, 24 extra trips.
    DISTINCT ON keeps the first row of each fragrance, and the ORDER BY makes that the cheapest.
    Testers and decants are left out, because they are not the same product as a full bottle.
    """
    if not fragrance_ids:
        return {}
    query = (
        select(
            Variant.fragrance_id,
            price_cents,
            Listing.currency,
            Variant.size_ml,
            Retailer.name,
        )
        .join(Listing.variant)
        .join(Listing.retailer)
        .where(
            Variant.fragrance_id.in_(fragrance_ids),
            Variant.kind == VariantKind.BOTTLE,
            Listing.in_stock,
            Listing.last_checked_at >= stale_cutoff(),
            Listing.currency == DEFAULT_CURRENCY,
        )
        .ext(distinct_on(Variant.fragrance_id))
        # At equal prices, the lower price per ml is the bigger bottle.
        .order_by(Variant.fragrance_id, price_cents, price_per_ml, Listing.id)
    )
    return {
        fragrance_id: BestPriceOut(
            price_cents=price,
            retailer=retailer,
            size_ml=float(size_ml),
            currency=currency,
        )
        for fragrance_id, price, currency, size_ml, retailer in session.execute(query)
    }


def stale_cutoff() -> datetime:
    """Listings last checked before this moment are too old to trust."""
    return datetime.now(UTC) - timedelta(hours=get_settings().stale_after_hours)


def list_brands(session: Session) -> Sequence[Brand]:
    return session.scalars(select(Brand).order_by(Brand.name)).all()


def to_summary(fragrance: Fragrance, best_price: BestPriceOut | None) -> FragranceSummary:
    return FragranceSummary(
        slug=fragrance.slug,
        name=fragrance.name,
        brand=BrandOut.model_validate(fragrance.brand),
        line=LineOut.model_validate(fragrance.line) if fragrance.line else None,
        concentration=fragrance.concentration,
        gender=fragrance.gender,
        release_year=fragrance.release_year,
        best_price=best_price,
    )
