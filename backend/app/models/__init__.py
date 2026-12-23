"""Import every model here so Alembic can see all tables."""

from app.models.base import Base
from app.models.catalog import (
    Brand,
    Concentration,
    Fragrance,
    Gender,
    Variant,
    VariantKind,
)
from app.models.pricing import Listing, PriceHistory, Retailer, SourceMapping

__all__ = [
    "Base",
    "Brand",
    "Concentration",
    "Fragrance",
    "Gender",
    "Listing",
    "PriceHistory",
    "Retailer",
    "SourceMapping",
    "Variant",
    "VariantKind",
]
