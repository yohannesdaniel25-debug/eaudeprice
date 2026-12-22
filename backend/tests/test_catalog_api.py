from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models import VariantKind
from tests.factories import add_fragrance, add_offer


def names(client: TestClient, **params: str | int) -> list[str]:
    response = client.get("/api/v1/fragrances", params=params)
    assert response.status_code == 200
    return [item["name"] for item in response.json()["items"]]


def test_offers_are_ranked_by_price_per_ml_with_out_of_stock_last(
    client: TestClient, session: Session
) -> None:
    sauvage = add_fragrance(session, "Dior", "Sauvage")
    add_offer(session, sauvage, price_cents=9000, size_ml="60")  # 150 cents per ml
    add_offer(session, sauvage, price_cents=12000, size_ml="100")  # 120 cents per ml
    add_offer(session, sauvage, price_cents=5000, size_ml="100", in_stock=False)

    offers = client.get(f"/api/v1/fragrances/{sauvage.slug}").json()["offers"]

    assert [(o["price_per_ml_cents"], o["in_stock"]) for o in offers] == [
        (120.0, True),
        (150.0, True),
        (50.0, False),
    ]


def test_best_price_only_counts_fresh_full_bottles_in_stock_in_usd(
    client: TestClient, session: Session
) -> None:
    aventus = add_fragrance(session, "Creed", "Aventus")
    cheapest = add_offer(session, aventus, price_cents=30000)
    add_offer(session, aventus, price_cents=20000, kind=VariantKind.TESTER)
    add_offer(session, aventus, price_cents=10000, in_stock=False)
    add_offer(session, aventus, price_cents=5000, currency="EUR")
    old = datetime.now(UTC) - timedelta(hours=49)
    add_offer(session, aventus, price_cents=4000, last_checked_at=old)

    best = client.get(f"/api/v1/fragrances/{aventus.slug}").json()["best_price"]

    assert best == {
        "total_cents": 30000,
        "retailer": cheapest.retailer.name,
        "size_ml": 100.0,
        "currency": "USD",
    }


def test_best_price_is_the_lowest_total_and_not_the_lowest_per_ml(
    client: TestClient, session: Session
) -> None:
    fragrance = add_fragrance(session, "Dior", "Sauvage")
    add_offer(session, fragrance, price_cents=12000, size_ml="100")  # 120 cents per ml
    add_offer(session, fragrance, price_cents=9000, size_ml="60")  # 150 cents per ml
    add_offer(session, fragrance, price_cents=8900, size_ml="60", shipping_cents=500)

    item = client.get("/api/v1/fragrances").json()["items"][0]

    assert (item["best_price"]["total_cents"], item["best_price"]["size_ml"]) == (9000, 60)


def test_shipping_counts_towards_the_ranking(client: TestClient, session: Session) -> None:
    fragrance = add_fragrance(session, "Dior", "Sauvage")
    add_offer(session, fragrance, price_cents=9900, shipping_cents=1000)
    add_offer(session, fragrance, price_cents=10000, shipping_cents=0)
    add_offer(session, fragrance, price_cents=12000, shipping_cents=None)

    offers = client.get(f"/api/v1/fragrances/{fragrance.slug}").json()["offers"]

    assert [(o["total_cents"], o["shipping_cents"]) for o in offers] == [
        (10000, 0),
        (10900, 1000),
        (12000, None),
    ]


def test_fragrance_without_offers_has_no_best_price(client: TestClient, session: Session) -> None:
    fragrance = add_fragrance(session, "Prada", "L'Homme")

    body = client.get(f"/api/v1/fragrances/{fragrance.slug}").json()

    assert body["best_price"] is None
    assert body["offers"] == []


def test_offers_not_checked_for_48_hours_are_left_out(client: TestClient, session: Session) -> None:
    fragrance = add_fragrance(session, "Dior", "Sauvage")
    now = datetime.now(UTC)
    add_offer(session, fragrance, price_cents=100, last_checked_at=now - timedelta(hours=49))
    add_offer(session, fragrance, price_cents=200, last_checked_at=now - timedelta(hours=47))

    offers = client.get(f"/api/v1/fragrances/{fragrance.slug}").json()["offers"]

    assert [o["total_cents"] for o in offers] == [200]


def test_search_matches_words_across_name_and_brand(client: TestClient, session: Session) -> None:
    add_fragrance(session, "Dior", "Sauvage")
    add_fragrance(session, "Dior", "Homme")
    add_fragrance(session, "Creed", "Aventus")

    assert names(client, q="dior SAUV") == ["Sauvage"]
    assert names(client, q="dior") == ["Homme", "Sauvage"]


def test_search_treats_wildcards_and_sql_as_plain_text(
    client: TestClient, session: Session
) -> None:
    add_fragrance(session, "Dior", "Sauvage")

    assert names(client, q="%") == []
    assert names(client, q="' OR 1=1 --") == []


def test_pages_cover_every_result_once(client: TestClient, session: Session) -> None:
    for brand in ("A", "B", "C", "D", "E"):
        add_fragrance(session, brand, "Same Name")

    seen = []
    for offset in (0, 2, 4):
        page = client.get("/api/v1/fragrances", params={"limit": 2, "offset": offset}).json()
        assert page["total"] == 5
        seen += [item["slug"] for item in page["items"]]

    assert len(seen) == len(set(seen)) == 5


def test_listing_uses_the_same_number_of_queries_for_any_page_size(
    client: TestClient, session: Session
) -> None:
    for i in range(10):
        add_offer(session, add_fragrance(session, f"Brand {i}", "Name"), price_cents=100)
    session.commit()
    connection = session.connection()

    def count_queries(limit: int) -> int:
        session.expunge_all()
        statements: list[str] = []

        def record(_c: object, _cur: object, sql: str, *_: object) -> None:
            if sql.startswith("SELECT"):
                statements.append(sql)

        event.listen(connection, "before_cursor_execute", record)
        client.get("/api/v1/fragrances", params={"limit": limit})
        event.remove(connection, "before_cursor_execute", record)
        return len(statements)

    assert count_queries(1) == count_queries(10) == 3


def test_unknown_fragrance_is_404(client: TestClient) -> None:
    assert client.get("/api/v1/fragrances/nope").status_code == 404


def test_page_size_is_capped(client: TestClient) -> None:
    assert client.get("/api/v1/fragrances", params={"limit": 101}).status_code == 422
