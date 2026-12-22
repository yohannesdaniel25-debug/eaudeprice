"""Pricing: where a fragrance is sold and for how much. This data changes daily."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt
from app.models.catalog import Fragrance, Variant


class Retailer(CreatedAt, Base):
    __tablename__ = "retailers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    domain: Mapped[str] = mapped_column(String(253), unique=True)
    country: Mapped[str | None] = mapped_column(String(2))
    affiliate_program: Mapped[str | None] = mapped_column(String(100))
    trust_score: Mapped[int | None]  # 0 to 100, set by hand

    __table_args__ = (CheckConstraint("trust_score BETWEEN 0 AND 100", name="trust_score_range"),)


class Listing(CreatedAt, Base):
    """The current offer for one variant at one retailer. The site reads prices from here."""

    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("variants.id", ondelete="RESTRICT"))
    retailer_id: Mapped[int] = mapped_column(ForeignKey("retailers.id", ondelete="RESTRICT"))
    # The retailer's own product id. URLs can change, so this is what identifies a listing.
    external_id: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    # Whole cents, because floats cannot store most decimal prices exactly.
    current_price_cents: Mapped[int]
    # 0 means free shipping. NULL means the source did not say.
    shipping_cents: Mapped[int | None]
    currency: Mapped[str] = mapped_column(String(3))
    in_stock: Mapped[bool]
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    variant: Mapped[Variant] = relationship()
    retailer: Mapped[Retailer] = relationship()

    __table_args__ = (
        # Lets an import run twice without creating a second copy of the same listing.
        UniqueConstraint("retailer_id", "external_id"),
        # Serves "cheapest offer for this variant first" straight from the index.
        Index(None, "variant_id", "current_price_cents"),
        CheckConstraint("current_price_cents > 0", name="price_positive"),
        CheckConstraint("shipping_cents >= 0", name="shipping_not_negative"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        # The URL becomes a link on the site, so block schemes such as javascript:
        CheckConstraint("url ~* '^https?://'", name="url_http"),
    )


class PriceHistory(Base):
    """Append-only log. Add a row only when a listing's price, shipping or stock changes."""

    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    price_cents: Mapped[int]
    shipping_cents: Mapped[int | None]
    in_stock: Mapped[bool]
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index(None, "listing_id", "observed_at"),
        CheckConstraint("price_cents > 0", name="price_positive"),
        CheckConstraint("shipping_cents >= 0", name="shipping_not_negative"),
    )


class SourceMapping(CreatedAt, Base):
    """Remembers that a source's product id means one of our fragrances or variants.

    Barcodes fit here too, with source "gtin", because one variant can have several.
    """

    __tablename__ = "source_mappings"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(50))
    external_id: Mapped[str] = mapped_column(String(200))
    fragrance_id: Mapped[int | None] = mapped_column(
        ForeignKey("fragrances.id", ondelete="CASCADE"), index=True
    )
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), index=True
    )

    fragrance: Mapped[Fragrance | None] = relationship()
    variant: Mapped[Variant | None] = relationship()

    __table_args__ = (
        UniqueConstraint("source", "external_id"),
        CheckConstraint("num_nonnulls(fragrance_id, variant_id) = 1", name="exactly_one_target"),
    )
