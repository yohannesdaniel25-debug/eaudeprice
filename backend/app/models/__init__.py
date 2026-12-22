"""Import every model here so Alembic can see all tables."""

from app.models.base import Base
from app.models.catalog import (
    Brand,
    Concentration,
    Fragrance,
    FragranceNote,
    Gender,
    Note,
    NotePosition,
    Variant,
    VariantKind,
)
from app.models.pricing import Listing, PriceHistory, Retailer, SourceMapping

__all__ = [
    "Base",
    "Brand",
    "Concentration",
    "Fragrance",
    "FragranceNote",
    "Gender",
    "Listing",
    "Note",
    "NotePosition",
    "PriceHistory",
    "Retailer",
    "SourceMapping",
    "Variant",
    "VariantKind",
]
