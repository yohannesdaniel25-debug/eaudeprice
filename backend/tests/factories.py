from datetime import UTC, datetime
from decimal import Decimal
from itertools import count

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Brand, Concentration, Fragrance, Listing, Retailer, Variant, VariantKind
from app.services.slugs import slugify

_ids = count(1)


def add_fragrance(
    session: Session, brand: str, name: str, concentration: Concentration = Concentration.EDP
) -> Fragrance:
    owner = session.scalar(select(Brand).where(Brand.name == brand))
    if owner is None:
        owner = Brand(name=brand, slug=slugify(brand))
    fragrance = Fragrance(
        brand=owner,
        name=name,
        slug=slugify(f"{brand} {name} {concentration}"),
        concentration=concentration,
    )
    session.add(fragrance)
    session.flush()
    return fragrance


def add_offer(
    session: Session,
    fragrance: Fragrance,
    *,
    price_cents: int,
    size_ml: str = "100",
    kind: VariantKind = VariantKind.BOTTLE,
    shipping_cents: int | None = 0,
    currency: str = "USD",
    in_stock: bool = True,
    last_checked_at: datetime | None = None,
) -> Listing:
    n = next(_ids)
    size = Decimal(size_ml)
    variant = session.scalar(
        select(Variant).where(
            Variant.fragrance_id == fragrance.id, Variant.size_ml == size, Variant.kind == kind
        )
    )
    listing = Listing(
        variant=variant or Variant(fragrance=fragrance, size_ml=size, kind=kind),
        retailer=Retailer(name=f"Shop {n}", domain=f"shop{n}.example"),
        external_id=str(n),
        url=f"https://shop{n}.example/item",
        current_price_cents=price_cents,
        shipping_cents=shipping_cents,
        currency=currency,
        in_stock=in_stock,
        last_checked_at=last_checked_at or datetime.now(UTC),
    )
    session.add(listing)
    session.flush()
    return listing
