"""Asks one Shopify store what it sells, through the catalog address every Shopify store has.

Shopify allows this for showing products to shoppers, and sets two limits that shape the code:
a price may be kept for at most 10 minutes, and nobody may copy a store's whole catalog. So
this is not a PriceSource like CJ, and nothing from here is ever written to Postgres.
https://shopify.dev/docs/agents/catalog
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from app.sources.base import SourceError


@dataclass(frozen=True, slots=True)
class ShopifyStore:
    name: str
    domain: str  # the exact host, because a redirect would lose the request body


STORES = (
    ShopifyStore("Olfactory Factory", "www.olfactoryfactoryllc.com"),
    ShopifyStore("Arvella", "arvellafragrance.com"),
    ShopifyStore("Fragrance Lord", "fragrancelord.com"),
    ShopifyStore("Maple Prime", "mapleprime.com"),
    ShopifyStore("Fragrance Nevaeh", "fragrance-nevaeh.com"),
    ShopifyStore("Aura Fragrance", "aurafragrance.com"),
    ShopifyStore("Venba Fragrance", "www.venbafragrance.com"),
    ShopifyStore("FragFlex", "fragflex.com"),
)

PRODUCTS_PER_SEARCH = 10


@dataclass(frozen=True, slots=True)
class LiveVariant:
    """One size of one product, as the store wrote it."""

    id: str
    title: str
    brand_hint: str  # other places where the store may name the brand
    url: str
    price_cents: int
    currency: str
    in_stock: bool


class StoreBusyError(SourceError):
    def __init__(self, retry_after: float) -> None:
        super().__init__("HTTP 429: the store asked us to slow down")
        self.retry_after = retry_after


async def search_store(
    client: httpx.AsyncClient, store: ShopifyStore, query: str, profile_url: str
) -> list[LiveVariant]:
    """One request, and no retry: a person is waiting for the page."""
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "search_catalog",
            "arguments": {
                "meta": {"ucp-agent": {"profile": profile_url}},
                "catalog": {
                    "query": query,
                    "context": {"address_country": "US", "currency": "USD"},
                    "pagination": {"limit": PRODUCTS_PER_SEARCH},
                },
            },
        },
    }
    try:
        response = await client.post(f"https://{store.domain}/api/ucp/mcp", json=body)
    except httpx.HTTPError as error:
        raise SourceError(f"could not connect ({type(error).__name__})") from None
    if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
        wait = response.headers.get("Retry-After", "")
        raise StoreBusyError(float(wait) if wait.isdecimal() else 0)
    if response.status_code != httpx.codes.OK:
        raise SourceError(f"HTTP {response.status_code}")
    try:
        products = response.json()["result"]["structuredContent"]["products"]
        return [variant for product in products for variant in _variants(product, store)]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise SourceError(f"unexpected answer ({type(error).__name__})") from None


def _variants(product: dict[str, Any], store: ShopifyStore) -> Iterator[LiveVariant]:
    # The tag "Brand_Christian Dior" and the address "dior-sauvage-edp" both name the brand.
    tags = [tag[6:] for tag in product.get("tags") or [] if tag.startswith("Brand_")]
    hint = " ".join([product["handle"].replace("-", " "), *tags])
    page = urlsplit(product["url"])
    # The address becomes a link on our page, so it has to be a page of this very store.
    if page.scheme != "https" or not _same_site(page.hostname or "", store.domain):
        raise ValueError
    for variant in product["variants"]:
        variant_id = variant["id"].rsplit("/", 1)[-1]
        # Opens the page with this size selected. Shopify's own parameters must stay as they are.
        query = urlencode([*parse_qsl(page.query, keep_blank_values=True), ("variant", variant_id)])
        yield LiveVariant(
            id=variant_id,
            title=_full_title(product["title"], variant["title"]),
            brand_hint=hint,
            url=urlunsplit(page._replace(query=query)),
            price_cents=int(variant["price"]["amount"]),  # Shopify already sends cents
            currency=variant["price"]["currency"],
            in_stock=variant["availability"]["available"] is True,
        )


def _full_title(product: str, variant: str) -> str:
    """ "Sauvage EDP" and "3.4 oz Tester" only mean something together."""
    title = f"{product} {variant}"
    # FragFlex writes M or W before the size for men and women.
    title = re.sub(r"\bM (?=\d+ ?ml)", "for Men ", title)
    title = re.sub(r"\bW (?=\d+ ?ml)", "for Women ", title)
    # Aura Fragrance explains what a tester is. The word tester itself stays.
    return re.sub(r"\(same liquid, plainer box\)", "", title, flags=re.IGNORECASE)


def _same_site(host: str, domain: str) -> bool:
    return host.removeprefix("www.") == domain.removeprefix("www.")
