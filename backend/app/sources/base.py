"""The adapter interface: every data source looks the same to the rest of the system.

To add a source, write a class with these methods. Nothing else has to change, because the
import code only knows about RawFragrance and RawOffer, never about a particular source.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.models import Concentration, Gender, NotePosition, VariantKind


@dataclass(frozen=True, slots=True)
class RawFragrance:
    external_id: str
    brand: str
    name: str
    concentration: Concentration
    brand_country: str | None = None
    gender: Gender | None = None
    release_year: int | None = None
    parfumo_url: str | None = None
    notes: dict[NotePosition, list[str]] = field(default_factory=dict)
    variants: list[tuple[Decimal, VariantKind]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class RawOffer:
    """An offer as the retailer describes it, before it is matched to our catalog."""

    external_id: str
    title: str
    url: str
    price: Decimal
    currency: str
    in_stock: bool
    brand: str | None = None
    gtin: str | None = None


class CatalogSource(Protocol):
    name: str

    def fetch_fragrances(self) -> Iterable[RawFragrance]: ...


class PriceSource(Protocol):
    name: str

    def fetch_offers(self, since: datetime | None) -> Iterable[RawOffer]: ...
