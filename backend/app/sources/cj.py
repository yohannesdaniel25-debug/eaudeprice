"""Reads one store's product feed from CJ, the affiliate network.

Stores such as FragranceX and Jomashop upload their products to CJ. After a store accepts us
as a partner, one request returns up to 1,000 of its products, so a whole store takes a few
requests instead of one per bottle.

API reference: https://docs.cj.com/docs/productfeed-api-search-query
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx

from app.sources.base import RawOffer, SourceError
from app.sources.http import RateLimiter, post_json

PAGE_SIZE = 1000

# "products" is used because it can go past 10,000 rows, by passing "nextPage" back as "page".
QUERY = """
query StoreProducts($company: ID!, $store: ID!, $website: ID!, $limit: Int, $page: String) {
  products(
    companyId: $company, partnerIds: [$store], currency: "USD", limit: $limit, page: $page
  ) {
    nextPage
    resultList {
      ... on Shopping {
        id
        title
        brand
        gtin
        condition
        isBundle
        availability
        lastUpdated
        price { amount currency }
        salePrice { amount currency }
        salePriceEffectiveDateStart
        salePriceEffectiveDateEnd
        shipping { price { amount currency } country }
        linkCode(pid: $website) { clickUrl }
      }
    }
  }
}
"""


class CjSource:
    def __init__(
        self,
        client: httpx.Client,
        limiter: RateLimiter,
        *,
        url: str,
        company_id: str,
        website_id: str,
        store_id: str,
    ) -> None:
        self._client = client
        self._limiter = limiter
        self._url = url
        self._variables = {
            "company": company_id,
            "website": website_id,
            "store": store_id,
            "limit": PAGE_SIZE,
        }

    def fetch_offers(self) -> Iterator[RawOffer]:
        """Yield offers page by page, so a large store never has to fit in memory at once."""
        page: str | None = None
        while True:
            variables = {**self._variables, "page": page}
            body = post_json(
                self._client, self._url, {"query": QUERY, "variables": variables}, self._limiter
            )
            # GraphQL reports a bad query with status 200 and an "errors" list.
            if body.get("errors"):
                raise SourceError(f"CJ refused the query: {body['errors'][0].get('message')}")
            products = body["data"]["products"]
            now = datetime.now(UTC)
            for row in products["resultList"]:
                offer = to_offer(row, now) if row else None
                if offer:
                    yield offer
            next_page = products["nextPage"]
            if not next_page or not products["resultList"]:
                return
            if next_page == page:
                raise SourceError("CJ returned the same page twice")
            page = next_page


def to_offer(row: dict[str, Any], now: datetime) -> RawOffer | None:
    """Turn one CJ product into our own shape. None if it has no link, title or price."""
    price = row.get("price") or {}
    link = (row.get("linkCode") or {}).get("clickUrl")
    if not (link and row.get("title") and price.get("amount")):
        return None
    if row.get("salePrice") and _sale_is_on(row, now):
        price = row["salePrice"]
    condition = (row.get("condition") or "new").lower()
    return RawOffer(
        external_id=str(row["id"]),
        title=row["title"],
        url=link,
        price=Decimal(str(price["amount"])),
        currency=price.get("currency") or "USD",
        # Preorder and backorder count as not in stock, because you cannot get the bottle now.
        in_stock=(row.get("availability") or "").lower().replace("_", " ") == "in stock",
        shipping=_us_shipping(row.get("shipping")),
        brand=row.get("brand"),
        gtin=_gtin14(row.get("gtin")),
        is_new=condition == "new" and (row.get("isBundle") or "no").lower() not in ("yes", "true"),
        updated_at=_time(row.get("lastUpdated")),
    )


def _sale_is_on(row: dict[str, Any], now: datetime) -> bool:
    start = _time(row.get("salePriceEffectiveDateStart"))
    end = _time(row.get("salePriceEffectiveDateEnd"))
    return (start is None or start <= now) and (end is None or now < end)


def _us_shipping(shipping: dict[str, Any] | None) -> Decimal | None:
    if not shipping or (shipping.get("country") or "US").upper() not in ("US", "USA"):
        return None
    price = shipping.get("price") or {}
    if price.get("amount") is None or (price.get("currency") or "USD") != "USD":
        return None
    return Decimal(str(price["amount"]))


def _time(value: str | None) -> datetime | None:
    if not value:
        return None
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _gtin14(value: str | None) -> str | None:
    """Write a barcode with 14 digits. US stores drop the leading zero that others keep."""
    digits = (value or "").strip()
    return digits.zfill(14) if digits.isdigit() and 8 <= len(digits) <= 14 else None
