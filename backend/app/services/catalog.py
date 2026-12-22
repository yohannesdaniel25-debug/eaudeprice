"""Catalog reads. The API routes stay thin and call these functions."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.config import get_settings
from app.models import (
    Brand,
    Fragrance,
    FragranceNote,
    Gender,
    Listing,
    Note,
    NotePosition,
    Retailer,
    Variant,
    VariantKind,
)
from app.schemas.catalog import (
    BestPriceOut,
    BrandOut,
    FragranceDetail,
    FragranceSummary,
    OfferOut,
    Page,
    PositionedNoteOut,
)

# Prices in different currencies cannot be ranked against each other without exchange
# rates, so every comparison stays inside one currency for now.
DEFAULT_CURRENCY = "USD"

NOTE_ORDER = {NotePosition.TOP: 0, NotePosition.HEART: 1, NotePosition.BASE: 2}

# What the buyer pays. Unknown shipping counts as 0 here, and the site says it is unknown.
total_cents = Listing.current_price_cents + func.coalesce(Listing.shipping_cents, 0)
price_per_ml = total_cents / Variant.size_ml


class FragranceSort(StrEnum):
    NAME = "name"
    NEWEST = "newest"


def list_fragrances(
    session: Session,
    *,
    q: str | None = None,
    brand: str | None = None,
    note: str | None = None,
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
    if note:
        query = query.where(Fragrance.notes.any(FragranceNote.note.has(Note.slug == note)))
    if gender:
        query = query.where(Fragrance.gender == gender)

    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    # The id is a tie breaker. Without it, rows with equal names could repeat across pages.
    order = {
        FragranceSort.NAME: (Fragrance.name, Fragrance.id),
        FragranceSort.NEWEST: (Fragrance.release_year.desc().nulls_last(), Fragrance.id),
    }[sort]
    fragrances = session.scalars(
        query.options(contains_eager(Fragrance.brand)).order_by(*order).limit(limit).offset(offset)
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
        .options(
            contains_eager(Fragrance.brand),
            selectinload(Fragrance.notes).joinedload(FragranceNote.note),
        )
    )
    if fragrance is None:
        return None

    notes = sorted(fragrance.notes, key=lambda n: (NOTE_ORDER[n.position], n.note.name))
    summary = to_summary(fragrance, best_prices(session, [fragrance.id]).get(fragrance.id))
    return FragranceDetail(
        **summary.model_dump(),
        notes=[
            PositionedNoteOut(name=n.note.name, slug=n.note.slug, position=n.position)
            for n in notes
        ],
        offers=list_offers(session, fragrance.id),
        parfumo_url=fragrance.parfumo_url,
    )


def list_offers(session: Session, fragrance_id: int) -> list[OfferOut]:
    """Every recently checked offer: in stock first, then cheapest per ml.

    Within one size, cheapest per ml and lowest total are the same order.
    """
    rows = session.execute(
        select(Listing, Variant, Retailer.name, total_cents, price_per_ml)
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
            listing_id=listing.id,
            retailer=retailer,
            url=listing.url,
            size_ml=float(variant.size_ml),
            kind=variant.kind,
            price_cents=listing.current_price_cents,
            shipping_cents=listing.shipping_cents,
            total_cents=total,
            price_per_ml_cents=round(float(per_ml), 2),
            currency=listing.currency,
            in_stock=listing.in_stock,
            last_checked_at=listing.last_checked_at,
        )
        for listing, variant, retailer, total, per_ml in rows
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
            total_cents,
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
        .order_by(Variant.fragrance_id, total_cents, price_per_ml, Listing.id)
    )
    return {
        fragrance_id: BestPriceOut(
            total_cents=total,
            retailer=retailer,
            size_ml=float(size_ml),
            currency=currency,
        )
        for fragrance_id, total, currency, size_ml, retailer in session.execute(query)
    }


def stale_cutoff() -> datetime:
    """Listings last checked before this moment are too old to trust."""
    return datetime.now(UTC) - timedelta(hours=get_settings().stale_after_hours)


def list_brands(session: Session) -> Sequence[Brand]:
    return session.scalars(select(Brand).order_by(Brand.name)).all()


def list_notes(session: Session) -> Sequence[Note]:
    return session.scalars(select(Note).order_by(Note.name)).all()


def to_summary(fragrance: Fragrance, best_price: BestPriceOut | None) -> FragranceSummary:
    return FragranceSummary(
        slug=fragrance.slug,
        name=fragrance.name,
        brand=BrandOut.model_validate(fragrance.brand),
        concentration=fragrance.concentration,
        gender=fragrance.gender,
        release_year=fragrance.release_year,
        best_price=best_price,
    )
