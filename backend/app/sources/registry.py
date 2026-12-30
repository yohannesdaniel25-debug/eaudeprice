"""Builds the right adapter for a store. A new source gets one more entry in BUILDERS."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

import httpx

from app.cache import get_redis
from app.config import get_settings
from app.sources.base import PriceSource, SourceError
from app.sources.cj import CjSource
from app.sources.http import RateLimiter


def _cj(client: httpx.Client, store_id: str) -> PriceSource:
    settings = get_settings()
    if not (settings.cj_api_token and settings.cj_company_id and settings.cj_website_id):
        raise SourceError("set CJ_API_TOKEN, CJ_COMPANY_ID and CJ_WEBSITE_ID first")
    client.headers["Authorization"] = f"Bearer {settings.cj_api_token.get_secret_value()}"
    return CjSource(
        client,
        # All CJ stores share one name, because the limit belongs to our account.
        RateLimiter(get_redis(), "cj", settings.cj_seconds_between_requests),
        url=settings.cj_api_url,
        company_id=settings.cj_company_id,
        website_id=settings.cj_website_id,
        store_id=store_id,
    )


BUILDERS: dict[str, Callable[[httpx.Client, str], PriceSource]] = {"cj": _cj}


@contextmanager
def open_source(source: str, store_id: str) -> Iterator[PriceSource]:
    if source not in BUILDERS:
        raise SourceError(f"there is no source called {source}")
    with httpx.Client(timeout=30) as client:
        yield BUILDERS[source](client, store_id)
