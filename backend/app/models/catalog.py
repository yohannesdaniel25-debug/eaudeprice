"""Catalog: what a fragrance is. This data changes rarely."""

from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, text_enum


class Concentration(StrEnum):
    PARFUM = "parfum"
    EDP = "edp"
    EDT = "edt"
    EDC = "edc"
    OTHER = "other"


class Gender(StrEnum):
    MEN = "men"
    WOMEN = "women"
    UNISEX = "unisex"


class VariantKind(StrEnum):
    BOTTLE = "bottle"
    TESTER = "tester"
    DECANT = "decant"
    GIFT_SET = "gift_set"


class Brand(CreatedAt, Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    country: Mapped[str | None] = mapped_column(String(2))  # ISO code such as FR

    fragrances: Mapped[list["Fragrance"]] = relationship(back_populates="brand")

    __table_args__ = (
        Index(
            "ix_brands_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class Line(CreatedAt, Base):
    """Fragrances of one brand that belong together, such as Sauvage or La Collection Privée.

    The website gives each line its own lettering and bottle drawing. Those live in the
    frontend, which finds them by the slug.
    """

    __tablename__ = "lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(400), unique=True)

    __table_args__ = (
        UniqueConstraint("brand_id", "name"),
        # The id alone is already unique. A foreign key to both columns needs this one too.
        UniqueConstraint("id", "brand_id"),
    )


class Fragrance(CreatedAt, Base):
    __tablename__ = "fragrances"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="RESTRICT"))
    line_id: Mapped[int | None] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(300))
    slug: Mapped[str] = mapped_column(String(500), unique=True)
    concentration: Mapped[Concentration] = mapped_column(text_enum(Concentration, "concentration"))
    gender: Mapped[Gender | None] = mapped_column(text_enum(Gender, "gender"))
    release_year: Mapped[int | None]
    parfumo_url: Mapped[str | None] = mapped_column(Text)

    brand: Mapped[Brand] = relationship(back_populates="fragrances")
    line: Mapped[Line | None] = relationship(foreign_keys=[line_id])
    variants: Mapped[list["Variant"]] = relationship(back_populates="fragrance")

    __table_args__ = (
        # The leading brand_id also makes this the index for "all fragrances of a brand".
        UniqueConstraint("brand_id", "name", "concentration"),
        # Both columns together, so a Dior fragrance can never end up in a Chanel line.
        ForeignKeyConstraint(
            ["line_id", "brand_id"], ["lines.id", "lines.brand_id"], ondelete="RESTRICT"
        ),
        CheckConstraint("parfumo_url LIKE 'https://www.parfumo.com/%'", name="parfumo_url_host"),
        # Trigram index: finds a piece of text inside a name without reading every row.
        Index(
            "ix_fragrances_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class Variant(CreatedAt, Base):
    """One thing you can buy: a size and kind of a fragrance, such as a 100 ml tester."""

    __tablename__ = "variants"

    id: Mapped[int] = mapped_column(primary_key=True)
    fragrance_id: Mapped[int] = mapped_column(ForeignKey("fragrances.id", ondelete="RESTRICT"))
    # One decimal place, because decants come in sizes such as 1.5 ml.
    size_ml: Mapped[Decimal] = mapped_column(Numeric(6, 1))
    kind: Mapped[VariantKind] = mapped_column(text_enum(VariantKind, "kind"))

    fragrance: Mapped[Fragrance] = relationship(back_populates="variants")

    __table_args__ = (
        UniqueConstraint("fragrance_id", "size_ml", "kind"),
        CheckConstraint("size_ml > 0", name="size_positive"),
    )
