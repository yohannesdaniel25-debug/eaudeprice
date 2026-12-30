import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest

from app.cache import get_redis
from app.sources import http
from app.sources.base import RawOffer, SourceError
from app.sources.cj import CjSource, to_offer
from app.sources.http import RateLimiter

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
ROW: dict[str, Any] = {
    "id": 123,
    "title": "Sauvage EDT 3.4 oz",
    "brand": "Dior",
    "gtin": "3348901250146",
    "condition": "new",
    "availability": "in stock",
    "lastUpdated": "2026-12-28T06:00:00Z",
    "price": {"amount": "99.00", "currency": "USD"},
    "salePrice": None,
    "shipping": {"price": {"amount": "5.95", "currency": "USD"}, "country": "US"},
    "linkCode": {"clickUrl": "https://www.anrdoezrs.net/click-1-2"},
}

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def naps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record every wait instead of really waiting."""
    waits: list[float] = []
    monkeypatch.setattr(http.time, "sleep", waits.append)
    monkeypatch.setattr(http.random, "uniform", lambda _a, _b: 0.0)
    # post_json took its default when it was defined, so replace that one too.
    monkeypatch.setattr(http.post_json, "__defaults__", (waits.append,))
    return waits


@pytest.fixture
def limiter() -> Iterator[RateLimiter]:
    get_redis().delete("rate-limit:test")
    yield RateLimiter(get_redis(), "test", 0, sleep=lambda _: None)
    get_redis().delete("rate-limit:test")


def read(limiter: RateLimiter, handler: Handler) -> list[RawOffer]:
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        source = CjSource(
            client,
            limiter,
            url="https://cj.example",
            company_id="1",
            website_id="2",
            store_id="3",
        )
        return list(source.fetch_offers())


def answer(rows: list[Any], next_page: str | None = None) -> httpx.Response:
    products = {"resultList": rows, "nextPage": next_page}
    return httpx.Response(200, json={"data": {"products": products}})


def test_reads_every_page(limiter: RateLimiter) -> None:
    pages: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        variables = json.loads(request.content)["variables"]
        assert (variables["company"], variables["website"], variables["store"]) == ("1", "2", "3")
        pages.append(variables["page"])
        # An empty object is how a product that is not a shopping item arrives.
        return answer([ROW, {}], "p2") if len(pages) == 1 else answer([{**ROW, "id": 124}])

    offers = read(limiter, handler)

    assert pages == [None, "p2"]
    assert [offer.external_id for offer in offers] == ["123", "124"]
    assert offers[0].price == Decimal("99.00")
    assert offers[0].shipping == Decimal("5.95")
    assert offers[0].gtin == "03348901250146"
    assert offers[0].in_stock


def test_tries_again_when_the_problem_may_pass(limiter: RateLimiter, naps: list[float]) -> None:
    answers = iter(
        [
            httpx.Response(503),
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.ReadTimeout("slow"),
            answer([ROW]),
        ]
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        result = next(answers)
        if isinstance(result, Exception):
            raise result
        return result

    assert len(read(limiter, handler)) == 1
    assert naps == [1.0, 7.0, 4.0]


@pytest.mark.parametrize(
    ("response", "calls", "message"),
    [
        (httpx.Response(503), 4, "HTTP 503"),
        (httpx.Response(401), 1, "check the API token"),
        (httpx.Response(400), 1, "HTTP 400"),
        (httpx.Response(429, headers={"Retry-After": "3600"}), 1, "HTTP 429"),
        (httpx.Response(200, text="<html>"), 1, "not valid JSON"),
        (httpx.Response(200, json={"errors": [{"message": "Unknown field"}]}), 1, "Unknown field"),
    ],
)
def test_gives_up_at_the_right_moment(
    limiter: RateLimiter, naps: list[float], response: httpx.Response, calls: int, message: str
) -> None:
    seen = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal seen
        seen += 1
        return response

    with pytest.raises(SourceError, match=message):
        read(limiter, handler)
    assert seen == calls


def test_all_workers_share_one_speed_limit() -> None:
    get_redis().delete("rate-limit:shared")
    waits: list[float] = []
    workers = [RateLimiter(get_redis(), "shared", 2.5, sleep=waits.append) for _ in range(3)]
    for worker in workers:
        worker.wait()
    get_redis().delete("rate-limit:shared")

    assert waits == pytest.approx([0, 2.5, 5], abs=0.2)


def offer(**changes: Any) -> RawOffer | None:
    return to_offer({**ROW, **changes}, NOW)


def test_uses_the_sale_price_only_while_the_sale_is_on() -> None:
    sale = {"salePrice": {"amount": 79.05, "currency": "USD"}}
    yesterday, tomorrow = ((NOW + timedelta(days=d)).isoformat() for d in (-1, 1))

    def price(**changes: Any) -> Decimal:
        result = offer(**sale, **changes)
        assert result is not None
        return result.price

    assert price() == Decimal("79.05")
    assert price(salePriceEffectiveDateStart=yesterday) == Decimal("79.05")
    assert price(salePriceEffectiveDateEnd=yesterday) == Decimal("99.00")
    assert price(salePriceEffectiveDateStart=tomorrow) == Decimal("99.00")


def test_unclear_values_are_never_guessed() -> None:
    abroad = offer(shipping={"price": {"amount": "3", "currency": "EUR"}, "country": "DE"})
    assert abroad is not None and abroad.shipping is None
    missing = offer(shipping=None, availability=None, condition="used", gtin="none")
    assert missing is not None
    assert (missing.shipping, missing.in_stock, missing.is_new, missing.gtin) == (
        None,
        False,
        False,
        None,
    )
    assert offer(linkCode=None) is None
    assert offer(price=None) is None
