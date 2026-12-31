"""Import every model here so Alembic can see all tables."""

from app.models.base import Base
from app.models.catalog import (
    Brand,
    Concentration,
    Fragrance,
    Gender,
    Line,
    Variant,
    VariantKind,
)
from app.models.pricing import (
    Listing,
    OfferReview,
    PriceHistory,
    Retailer,
    ReviewReason,
    ReviewStatus,
    SourceMapping,
    StoreFeed,
)

__all__ = [
    "Base",
    "Brand",
    "Concentration",
    "Fragrance",
    "Gender",
    "Line",
    "Listing",
    "OfferReview",
    "PriceHistory",
    "Retailer",
    "ReviewReason",
    "ReviewStatus",
    "SourceMapping",
    "StoreFeed",
    "Variant",
    "VariantKind",
]
