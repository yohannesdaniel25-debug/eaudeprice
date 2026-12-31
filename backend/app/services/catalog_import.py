"""Copies fragrances from any CatalogSource into the database."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Brand, Fragrance, Line, SourceMapping, Variant
from app.services.slugs import slugify
from app.sources.base import CatalogSource, RawFragrance


def import_catalog(session: Session, source: CatalogSource) -> int:
    """Insert or update every fragrance from the source, and return how many there were.

    This is idempotent: running it twice leaves the database the same as running it once.
    The caller commits, so either the whole import is saved or none of it is.
    """
    count = 0
    for raw in source.fetch_fragrances():
        _import_one(session, source.name, raw)
        count += 1
    # The upserts below bypass the ORM, so drop anything it loaded earlier.
    session.expire_all()
    return count


def _import_one(session: Session, source: str, raw: RawFragrance) -> None:
    brand_id = _upsert_brand(session, raw)
    values: dict[str, object] = {"gender": raw.gender, "release_year": raw.release_year}
    # Most sources know nothing about Parfumo, and they must not erase a link we have.
    if raw.parfumo_url:
        values["parfumo_url"] = raw.parfumo_url
    # The same goes for the line.
    if raw.line:
        values["line_id"] = _upsert_line(session, brand_id, raw.brand, raw.line)
    known_id = session.scalar(
        select(SourceMapping.fragrance_id).where(
            SourceMapping.source == source, SourceMapping.external_id == raw.external_id
        )
    )
    if known_id is not None:
        # Keep the slug even if the name changed, so existing links keep working.
        fragrance = session.get_one(Fragrance, known_id, populate_existing=True)
        if fragrance.brand_id != brand_id:
            fragrance.brand_id = brand_id
            fragrance.line_id = None  # The old line belongs to the old brand.
        fragrance.name = raw.name
        fragrance.concentration = raw.concentration
        for column, value in values.items():
            setattr(fragrance, column, value)
        session.flush()
        fragrance_id = known_id
    else:
        fragrance_id = session.scalars(
            insert(Fragrance)
            .values(
                brand_id=brand_id,
                name=raw.name,
                slug=slugify(f"{raw.brand} {raw.name} {raw.concentration}"),
                concentration=raw.concentration,
                **values,
            )
            .on_conflict_do_update(
                index_elements=["brand_id", "name", "concentration"], set_=values
            )
            .returning(Fragrance.id)
        ).one()
        session.execute(
            insert(SourceMapping)
            .values(source=source, external_id=raw.external_id, fragrance_id=fragrance_id)
            .on_conflict_do_nothing()
        )

    if raw.variants:
        session.execute(
            insert(Variant)
            .values(
                [
                    {"fragrance_id": fragrance_id, "size_ml": size, "kind": kind}
                    for size, kind in raw.variants
                ]
            )
            .on_conflict_do_nothing()
        )


def _upsert_brand(session: Session, raw: RawFragrance) -> int:
    slug = slugify(raw.brand)
    brand_id = session.scalar(select(Brand.id).where(Brand.slug == slug))
    if brand_id is None:
        brand = Brand(name=raw.brand, slug=slug, country=raw.brand_country)
        session.add(brand)
        session.flush()
        brand_id = brand.id
    return brand_id


def _upsert_line(session: Session, brand_id: int, brand: str, name: str) -> int:
    slug = slugify(f"{brand} {name}")
    line_id = session.scalar(select(Line.id).where(Line.slug == slug))
    if line_id is None:
        line = Line(brand_id=brand_id, name=name, slug=slug)
        session.add(line)
        session.flush()
        line_id = line.id
    return line_id
