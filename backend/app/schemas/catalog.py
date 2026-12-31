"""The shapes the API returns. The frontend generates its TypeScript types from these."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import Concentration, Gender, VariantKind


class FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BrandOut(FromModel):
    name: str
    slug: str


class LineOut(FromModel):
    name: str
    slug: str


class BestPriceOut(BaseModel):
    """The lowest price to own a full bottle, in stock and checked recently.

    This is the price of the item, not the price per ml, so it is often a small size.
    """

    price_cents: int
    retailer: str
    size_ml: float
    currency: str


class FragranceSummary(BaseModel):
    slug: str
    name: str
    brand: BrandOut
    line: LineOut | None  # None when the fragrance is not part of a line
    concentration: Concentration
    gender: Gender | None
    release_year: int | None
    best_price: BestPriceOut | None


class OfferOut(BaseModel):
    id: str  # only used to tell the rows apart
    retailer: str
    url: str
    size_ml: float
    kind: VariantKind
    price_cents: int
    price_per_ml_cents: float  # price_cents divided by size_ml
    currency: str
    in_stock: bool
    last_checked_at: datetime


class LiveOffersOut(BaseModel):
    """Prices asked from the stores just now, or at most 10 minutes ago."""

    offers: list[OfferOut]
    failed_stores: list[str]


class FragranceDetail(FragranceSummary):
    offers: list[OfferOut]
    parfumo_url: str | None


class PricePoint(BaseModel):
    """The lowest price from this moment until the next point."""

    at: datetime
    price_cents: int | None  # None when no store had it in stock


class PriceHistoryOut(BaseModel):
    currency: str
    points: list[PricePoint]


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int
