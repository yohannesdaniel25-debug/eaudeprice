from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Base,
    Concentration,
    Fragrance,
    Line,
    Listing,
    PriceHistory,
    SourceMapping,
    VariantKind,
)
from app.seed.__main__ import STARTER_CATALOG
from app.seed.demo_prices import add_demo_prices
from app.services.catalog_import import import_catalog
from app.sources.base import RawFragrance
from app.sources.json_catalog import JsonCatalogSource

SAUVAGE = RawFragrance(
    external_id="1",
    brand="Dior",
    name="Sauvage",
    concentration=Concentration.EDT,
    variants=[(Decimal("100"), VariantKind.BOTTLE)],
)


class FakeSource:
    def __init__(self, name: str, *fragrances: RawFragrance) -> None:
        self.name = name
        self.fragrances = fragrances

    def fetch_fragrances(self) -> Iterable[RawFragrance]:
        return self.fragrances


def row_counts(session: Session) -> dict[str, int]:
    return {
        table.name: session.scalar(select(func.count()).select_from(table)) or 0
        for table in Base.metadata.sorted_tables
    }


def test_seeding_twice_changes_nothing(session: Session) -> None:
    def seed() -> dict[str, int]:
        import_catalog(session, JsonCatalogSource("starter", STARTER_CATALOG))
        add_demo_prices(session)
        return row_counts(session)

    first = seed()
    assert first["fragrances"] > 20
    empty = {table for table, rows in first.items() if rows == 0}
    assert empty == {"store_feeds", "offer_reviews"}, "only real stores fill these"
    assert seed() == first


def test_second_import_updates_facts_but_keeps_the_link(
    client: TestClient, session: Session
) -> None:
    import_catalog(session, FakeSource("a", SAUVAGE))
    changed = replace(SAUVAGE, name="Sauvage New", release_year=2015)
    import_catalog(session, FakeSource("a", changed))

    body = client.get("/api/v1/fragrances/dior-sauvage-edt").json()
    assert body["name"] == "Sauvage New"
    assert body["release_year"] == 2015


def test_a_source_without_a_parfumo_link_keeps_the_saved_one(session: Session) -> None:
    url = "https://www.parfumo.com/Perfumes/Dior/Sauvage_Eau_de_Toilette"
    import_catalog(session, FakeSource("a", replace(SAUVAGE, parfumo_url=url)))
    import_catalog(session, FakeSource("b", SAUVAGE))

    assert session.scalars(select(Fragrance.parfumo_url)).one() == url


def test_two_sources_share_one_fragrance(session: Session) -> None:
    import_catalog(session, FakeSource("a", SAUVAGE))
    import_catalog(session, FakeSource("b", replace(SAUVAGE, external_id="xyz")))

    fragrance_id = session.scalars(select(Fragrance.id)).one()
    assert session.scalars(select(SourceMapping.fragrance_id)).all() == [fragrance_id] * 2


def test_demo_history_ends_at_the_current_price(session: Session) -> None:
    import_catalog(session, FakeSource("a", SAUVAGE))
    add_demo_prices(session)

    listing = session.scalars(select(Listing)).first()
    assert listing is not None
    latest = session.scalar(
        select(PriceHistory.price_cents)
        .where(PriceHistory.listing_id == listing.id)
        .order_by(PriceHistory.observed_at.desc())
    )
    assert latest == listing.current_price_cents


def test_fragrances_of_one_line_share_it(client: TestClient, session: Session) -> None:
    line = replace(SAUVAGE, line="Sauvage")
    edp = replace(line, external_id="2", concentration=Concentration.EDP)
    import_catalog(session, FakeSource("a", line, edp))
    # A source that knows nothing about lines must not erase them.
    import_catalog(session, FakeSource("b", SAUVAGE))

    assert session.scalar(select(func.count()).select_from(Line)) == 1
    items = client.get("/api/v1/fragrances").json()["items"]
    assert [i["line"] for i in items] == [{"name": "Sauvage", "slug": "dior-sauvage"}] * 2


def test_a_fragrance_that_changes_brand_leaves_its_old_line(session: Session) -> None:
    import_catalog(session, FakeSource("a", replace(SAUVAGE, line="Sauvage")))
    import_catalog(session, FakeSource("a", replace(SAUVAGE, brand="Chanel")))
    assert session.scalars(select(Fragrance)).one().line is None
