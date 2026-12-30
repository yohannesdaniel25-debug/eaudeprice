"""The stores are pretend ones. The tests never go online."""

import asyncio
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from redis import Redis, RedisError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cache import get_redis
from app.main import app
from app.models import Concentration, Fragrance, Gender, Listing, PriceHistory
from app.services import live_prices
from app.services.live_prices import get_client_factory
from app.sources.shopify import STORES
from tests.factories import add_fragrance

type Handler = Callable[[httpx.Request], httpx.Response]
VENBA = "www.venbafragrance.com"


def product(
    title: str, *variants: tuple[str, int, bool], domain: str = VENBA, handle: str = "item"
) -> dict[str, Any]:
    return {
        "title": title,
        "handle": handle,
        "url": f"https://{domain}/products/{handle}?shclid=abc",
        "variants": [
            {
                "id": f"gid://shopify/ProductVariant/{number}",
                "title": label,
                "price": {"amount": cents, "currency": "USD"},
                "availability": {"available": available},
            }
            for number, (label, cents, available) in enumerate(variants, start=1)
        ],
    }


def answer(*products: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"result": {"structuredContent": {"products": products}}})


class Stores:
    """Every store is empty until a test says what it answers."""

    def __init__(self) -> None:
        self.handlers: dict[str, Handler] = {}
        self.requests: list[httpx.Request] = []

    def sells(self, *products: dict[str, Any], domain: str = VENBA) -> None:
        self.handlers[domain] = lambda _: answer(*products)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        handler = self.handlers.get(request.url.host, lambda _: answer())
        response = handler(request)
        if delay := response.headers.get("test-delay"):
            await asyncio.sleep(float(delay))
        return response


@pytest.fixture
def stores() -> Iterator[Stores]:
    stores = Stores()
    app.dependency_overrides[get_client_factory] = lambda: (
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(stores.handle))
    )
    yield stores
    app.dependency_overrides.pop(get_client_factory, None)
    if keys := list(get_redis().scan_iter("live-price:*")):
        get_redis().delete(*keys)


@pytest.fixture
def sauvage(session: Session) -> Fragrance:
    fragrance = add_fragrance(session, "Dior", "Sauvage", Concentration.EDT)
    fragrance.gender = Gender.MEN
    session.commit()
    return fragrance


def get(client: TestClient, fragrance: Fragrance) -> dict[str, Any]:
    response = client.get(f"/api/v1/fragrances/{fragrance.slug}/live-offers")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_only_certain_matches_are_shown(
    client: TestClient, stores: Stores, sauvage: Fragrance
) -> None:
    stores.sells(
        product(
            "Dior Sauvage EDT",
            ("3.4 oz / 100 ml Retail Bottle", 9999, True),
            ("3.4 oz / 100 ml (Tester with Cap)", 8999, False),
            ("5mL Sample", 1399, True),
            ("3.4 oz / 100 ml (No Box)", 7000, True),
            ("8 ml Travel Spray", 2000, True),  # sealed or refilled? The store does not say.
            ("3 piece gift set", 12000, True),
            ("2 oz / 60 ml", 0, True),
        ),
        product("Dior Sauvage EDP", ("100 ml", 5000, True)),
        product("Dior Sauvage", ("100 ml", 5000, True)),
        product("Dior Sauvage Elixir EDT", ("100 ml", 5000, True)),
    )

    offers = get(client, sauvage)["offers"]

    assert [(o["kind"], o["size_ml"], o["total_cents"], o["in_stock"]) for o in offers] == [
        ("bottle", 100, 9999, True),
        ("decant", 5, 1399, True),
        ("tester", 100, 8999, False),
    ]
    assert offers[0]["shipping_cents"] is None
    # The size is selected, and Shopify's own parameter is still there.
    assert offers[0]["url"] == f"https://{VENBA}/products/item?shclid=abc&variant=1"


@pytest.mark.parametrize(
    ("title", "label", "handle", "size_ml"),
    [
        ("Sauvage EDT", "3.4 oz. / 100ml", "dior-sauvage-edt", 100),
        ("Sauvage Dior for Men EDT", "2.0 OZ / Regular Box", "sauvage", 60),
        ("Sauvage by Christian Dior For Man", "Christian Dior Sauvage EDT M 30ml Boxed", "s", 30),
        ("Dior Sauvage EDT", "6.7 oz. / 200ml Eau de Toilette Spray (Brand New)", "s", 200),
    ],
)
def test_each_store_writes_titles_its_own_way(
    client: TestClient,
    stores: Stores,
    sauvage: Fragrance,
    title: str,
    label: str,
    handle: str,
    size_ml: int,
) -> None:
    stores.sells(product(title, (label, 9000, True), handle=handle))
    assert [o["size_ml"] for o in get(client, sauvage)["offers"]] == [size_ml]


def test_a_title_without_a_brand_anywhere_is_not_trusted(
    client: TestClient, stores: Stores, sauvage: Fragrance
) -> None:
    stores.sells(product("Sauvage EDT", ("100 ml", 9000, True), handle="sauvage-edt"))
    assert get(client, sauvage)["offers"] == []


def test_answers_are_kept_for_less_than_10_minutes_and_never_saved(
    client: TestClient, stores: Stores, sauvage: Fragrance, session: Session
) -> None:
    stores.sells(product("Dior Sauvage EDT", ("100 ml", 9000, True)))

    assert get(client, sauvage) == get(client, sauvage)

    assert len(stores.requests) == len(STORES)
    redis = get_redis()
    ages = [redis.ttl(key) for key in redis.scan_iter(f"live-price:*:{sauvage.id}")]
    assert len(ages) == len(STORES)
    assert all(0 < age < 600 for age in ages)
    assert session.scalar(select(func.count()).select_from(Listing)) == 0
    assert session.scalar(select(func.count()).select_from(PriceHistory)) == 0


@pytest.mark.parametrize(
    "broken",
    [
        httpx.Response(403),
        httpx.Response(500),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"error": {"message": "no"}}),
        answer(product("Dior Sauvage EDT", ("100 ml", 1, True), domain="evil.example")),
        answer({"title": "Dior Sauvage EDT"}),
    ],
)
def test_a_broken_store_does_not_hide_the_others(
    client: TestClient, stores: Stores, sauvage: Fragrance, broken: httpx.Response
) -> None:
    stores.sells(product("Dior Sauvage EDT", ("100 ml", 9000, True)))
    stores.handlers["fragflex.com"] = lambda _: broken

    body = get(client, sauvage)

    assert [o["retailer"] for o in body["offers"]] == ["Venba Fragrance"]
    assert body["failed_stores"] == ["FragFlex"]
    # It gets a pause, but a short one.
    assert 0 < get_redis().ttl(f"live-price:fragflex.com:{sauvage.id}") <= 60


def test_a_slow_store_is_left_out(
    client: TestClient, stores: Stores, sauvage: Fragrance, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(live_prices, "DEADLINE_SECONDS", 0.2)
    stores.sells(product("Dior Sauvage EDT", ("100 ml", 9000, True)))
    stores.handlers["fragflex.com"] = lambda _: httpx.Response(200, headers={"test-delay": "30"})

    body = get(client, sauvage)

    assert len(body["offers"]) == 1
    assert body["failed_stores"] == ["FragFlex"]


def test_a_store_that_asks_for_a_pause_gets_it(
    client: TestClient, stores: Stores, sauvage: Fragrance
) -> None:
    stores.handlers[VENBA] = lambda _: httpx.Response(429, headers={"Retry-After": "200"})
    assert get(client, sauvage)["failed_stores"] == ["Venba Fragrance"]
    assert 190 < get_redis().ttl(f"live-price:{VENBA}:{sauvage.id}") <= 200


def test_visitors_at_the_same_moment_share_one_request(stores: Stores) -> None:
    """Ten people open one page together. Each store must still get only one request."""
    redis = get_redis()
    start = threading.Barrier(10)

    def visit(_: int) -> int:
        lookup = live_prices._Lookup(redis, 0)
        start.wait()
        mine = [store for store in STORES if lookup.claim(store)]
        for store in mine:
            lookup.save(store, {"failed": False, "keep_seconds": 60, "offers": []})
        lookup.wait_for(list(STORES))
        return len(mine)

    with ThreadPoolExecutor(10) as pool:
        assert sum(pool.map(visit, range(10))) == len(STORES)


def test_no_store_is_asked_when_redis_is_down(
    client: TestClient, stores: Stores, sauvage: Fragrance, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RedisError

    monkeypatch.setattr(Redis, "mget", fail)
    body = get(client, sauvage)
    assert body["offers"] == []
    assert len(body["failed_stores"]) == len(STORES)
    assert stores.requests == []


def test_unknown_fragrance(client: TestClient, stores: Stores) -> None:
    assert client.get("/api/v1/fragrances/nope/live-offers").status_code == 404
    assert stores.requests == []
