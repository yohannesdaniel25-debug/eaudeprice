"""Prices that are looked up while somebody waits for the page.

This is the cache-aside pattern: look in Redis first, ask the store only when the answer is
missing, then keep the answer for the next visitor.
"""

import asyncio
import json
import logging
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
from fastapi import Depends
from redis import Redis, RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Fragrance, VariantKind
from app.schemas.catalog import LiveOffersOut, OfferOut
from app.services.catalog import DEFAULT_CURRENCY
from app.services.offer_matching import Matcher
from app.services.price_refresh import load_matcher
from app.sources.base import SourceError
from app.sources.shopify import STORES, LiveVariant, ShopifyStore, StoreBusyError, search_store

logger = logging.getLogger(__name__)

# Shopify's limit is 10 minutes. The last minute is spare, for the trip to the browser.
KEEP_SECONDS = 9 * 60
# A broken store is left alone for a minute, so it does not slow down every visitor.
KEEP_FAILURE_SECONDS = 60
# All stores together get this long. Whoever is slower is left out of this page.
DEADLINE_SECONDS = 3.0
# "0.34 oz" can be a sealed travel bottle or a refilled sample, and most stores do not say which.
SMALLEST_BOTTLE_ML = 20

ClientFactory = Callable[[], httpx.AsyncClient]


def get_client_factory() -> ClientFactory:
    return lambda: httpx.AsyncClient(
        timeout=DEADLINE_SECONDS, headers={"User-Agent": "price-comparison/1.0"}
    )


LiveClientDep = Annotated[ClientFactory, Depends(get_client_factory)]


def get_live_offers(
    session: Session, redis: Redis, slug: str, open_client: ClientFactory
) -> LiveOffersOut | None:
    fragrance = session.scalar(select(Fragrance).where(Fragrance.slug == slug))
    if fragrance is None:
        return None
    if not get_settings().live_prices:
        return LiveOffersOut(offers=[], failed_stores=[])

    lookup = _Lookup(redis, fragrance.id)
    try:
        answers = lookup.cached(STORES)
        mine = [store for store in STORES if store.name not in answers and lookup.claim(store)]
        if mine:
            matcher = load_matcher(session)
            query = f"{fragrance.brand.name} {fragrance.name}"
            # Give the database connection back before waiting for the stores. Otherwise a few
            # slow stores could hold every connection, and even the search page would stop.
            session.commit()
            answers |= asyncio.run(_ask(mine, query, matcher, fragrance.id, open_client))
            for store in mine:
                lookup.save(store, answers[store.name])
        # Somebody else is asking the rest right now, so wait for that answer instead.
        answers |= lookup.wait_for([store for store in STORES if store.name not in answers])
    except RedisError:
        # Without the cache, every visit would hit every store. Showing none is kinder.
        logger.warning("Live prices are off because Redis is not reachable")
        return LiveOffersOut(offers=[], failed_stores=[store.name for store in STORES])

    offers = [OfferOut.model_validate(o) for a in answers.values() for o in a["offers"]]
    offers.sort(key=lambda o: (not o.in_stock, o.price_per_ml_cents, o.id))
    failed = [s.name for s in STORES if s.name not in answers or answers[s.name]["failed"]]
    return LiveOffersOut(offers=offers, failed_stores=failed)


class _Lookup:
    """The part of Redis that belongs to one fragrance."""

    def __init__(self, redis: Redis, fragrance_id: int) -> None:
        self._redis = redis
        self._fragrance_id = fragrance_id
        self._deadline = time.monotonic() + DEADLINE_SECONDS

    def _key(self, store: ShopifyStore) -> str:
        return f"live-price:{store.domain}:{self._fragrance_id}"

    def cached(self, stores: Iterable[ShopifyStore]) -> dict[str, Any]:
        stores = list(stores)
        if not stores:
            return {}
        values: Any = self._redis.mget([self._key(store) for store in stores])
        return {s.name: json.loads(v) for s, v in zip(stores, values, strict=True) if v}

    def claim(self, store: ShopifyStore) -> bool:
        """True for one visitor only. If 100 people open a page at once, a store gets 1 request.

        The claim is never deleted, only left to expire. Deleting it after the answer is saved
        would let in a visitor who looked for the answer just before it was there.
        """
        seconds = int(DEADLINE_SECONDS) + 2
        return bool(self._redis.set(f"{self._key(store)}:asking", "1", nx=True, ex=seconds))

    def save(self, store: ShopifyStore, answer: dict[str, Any]) -> None:
        self._redis.set(self._key(store), json.dumps(answer), ex=answer["keep_seconds"])

    def wait_for(self, stores: list[ShopifyStore]) -> dict[str, Any]:
        found = self.cached(stores)
        while len(found) < len(stores) and time.monotonic() < self._deadline:
            time.sleep(0.1)
            found = self.cached(stores)
        return found


async def _ask(
    stores: list[ShopifyStore],
    query: str,
    matcher: Matcher,
    fragrance_id: int,
    open_client: ClientFactory,
) -> dict[str, Any]:
    """Ask all stores at the same time, so the wait is the slowest store and not the sum."""
    profile_url = get_settings().shopify_agent_profile_url

    async def ask(client: httpx.AsyncClient, store: ShopifyStore) -> dict[str, Any]:
        checked_at = datetime.now(UTC)
        keep = KEEP_FAILURE_SECONDS
        try:
            async with asyncio.timeout(DEADLINE_SECONDS):
                variants = await search_store(client, store, query, profile_url)
        except TimeoutError:
            problem = "no answer in time"
        except StoreBusyError as error:
            problem = str(error)
            keep = int(min(max(error.retry_after, KEEP_FAILURE_SECONDS), KEEP_SECONDS))
        except SourceError as error:
            problem = str(error)
        else:
            offers = _pick_offers(variants, matcher, fragrance_id, store, checked_at)
            return {
                "failed": False,
                "keep_seconds": KEEP_SECONDS,
                "offers": [offer.model_dump(mode="json") for offer in offers],
            }
        logger.warning("No live prices from %s: %s", store.name, problem)
        return {"failed": True, "keep_seconds": keep, "offers": []}

    async with open_client() as client:
        answers = await asyncio.gather(*(ask(client, store) for store in stores))
    return {store.name: answer for store, answer in zip(stores, answers, strict=True)}


def _pick_offers(
    variants: list[LiveVariant],
    matcher: Matcher,
    fragrance_id: int,
    store: ShopifyStore,
    checked_at: datetime,
) -> list[OfferOut]:
    """Keep only certain matches, because nobody can review a price that is gone in 10 minutes."""
    best: dict[tuple[float, VariantKind], OfferOut] = {}
    for variant in variants:
        brand = matcher.brand_in(variant.title) or matcher.brand_in(variant.brand_hint)
        match = matcher.match(variant.title, brand)
        if match is None or match.doubt or match.fragrance_id != fragrance_id:
            continue
        if match.kind == VariantKind.BOTTLE and match.size_ml < SMALLEST_BOTTLE_ML:
            continue
        if variant.currency != DEFAULT_CURRENCY or variant.price_cents <= 0:
            continue
        size_ml = float(match.size_ml)
        offer = OfferOut(
            id=f"shopify-{variant.id}",
            retailer=store.name,
            url=variant.url,
            size_ml=size_ml,
            kind=match.kind,
            price_cents=variant.price_cents,
            shipping_cents=None,  # Shopify only tells it at checkout.
            total_cents=variant.price_cents,
            price_per_ml_cents=round(variant.price_cents / size_ml, 2),
            currency=variant.currency,
            in_stock=variant.in_stock,
            last_checked_at=checked_at,
        )
        # A store may list the same bottle twice. Show the cheapest one that can be bought.
        key = (size_ml, match.kind)
        if key not in best or _rank(offer) < _rank(best[key]):
            best[key] = offer
    return list(best.values())


def _rank(offer: OfferOut) -> tuple[bool, int]:
    return not offer.in_stock, offer.total_cents
