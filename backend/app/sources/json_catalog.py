"""Catalog source that reads a JSON file, used for the starter data."""

import json
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from app.models import Concentration, Gender, NotePosition, VariantKind
from app.sources.base import RawFragrance


class JsonCatalogSource:
    def __init__(self, name: str, path: Path) -> None:
        self.name = name
        self.path = path

    def fetch_fragrances(self) -> Iterable[RawFragrance]:
        for row in json.loads(self.path.read_text(encoding="utf-8")):
            yield RawFragrance(
                external_id=row["id"],
                brand=row["brand"],
                name=row["name"],
                concentration=Concentration(row["concentration"]),
                brand_country=row.get("brand_country"),
                gender=Gender(row["gender"]) if row.get("gender") else None,
                release_year=row.get("release_year"),
                parfumo_url=row.get("parfumo_url"),
                notes={NotePosition(p): names for p, names in row.get("notes", {}).items()},
                variants=[
                    (Decimal(str(size)), VariantKind.BOTTLE) for size in row.get("sizes_ml", [])
                ],
            )
