"""The adapter interface: every data source looks the same to the rest of the system.

To add a source, write a class with these methods. Nothing else has to change, because the
import code only knows about RawFragrance and RawOffer, never about a particular source.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.models import Concentration, Gender, VariantKind


@dataclass(frozen=True, slots=True)
class RawFragrance:
    external_id: str
    brand: str
    name: str
    concentration: Concentration
    brand_country: str | None = None
    line: str | None = None  # None when the source does not say
    gender: Gender | None = None
    release_year: int | None = None
    parfumo_url: str | None = None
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
    shipping: Decimal | None = None  # None when the source does not say
    brand: str | None = None
    gtin: str | None = None  # the barcode, padded with zeros to 14 digits
    is_new: bool = True  # False for used, refurbished or damaged items
    updated_at: datetime | None = None  # when the store itself last changed this product


class SourceError(Exception):
    """A source could not be read. The message is saved, so it must never contain a secret."""


class CatalogSource(Protocol):
    name: str

    def fetch_fragrances(self) -> Iterable[RawFragrance]: ...


class PriceSource(Protocol):
    """Every offer of one store. Raises SourceError if the list could not be read to its end."""

    def fetch_offers(self) -> Iterable[RawOffer]: ...
