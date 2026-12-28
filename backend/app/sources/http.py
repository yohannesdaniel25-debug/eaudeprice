"""What every source needs to call an API politely: a speed limit and careful retries."""

import logging
import random
import time
from collections.abc import Callable
from typing import Any

import httpx
from redis import Redis

from app.sources.base import SourceError

logger = logging.getLogger(__name__)

RETRY_WAITS = (1.0, 2.0, 4.0)
LONGEST_WAIT = 60.0

# Runs inside Redis as one step, so two workers can never be given the same slot.
# KEYS[1] holds the time of the last slot given out, in milliseconds.
RESERVE_SLOT = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
local slot = math.max(now, tonumber(redis.call('GET', KEYS[1]) or 0) + tonumber(ARGV[1]))
redis.call('SET', KEYS[1], string.format('%.0f', slot), 'PX', slot - now + ARGV[1] + 1000)
return slot - now
"""


class RateLimiter:
    """Spaces out requests, counting every worker together.

    The count has to live in Redis. If each worker counted on its own, four workers would
    send four times as many requests as allowed.
    """

    def __init__(
        self,
        redis: Redis,
        name: str,
        seconds_between: float,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._redis = redis
        self._key = f"rate-limit:{name}"
        self._gap_ms = round(seconds_between * 1000)
        self._sleep = sleep

    def wait(self) -> None:
        wait_ms = self._redis.eval(RESERVE_SLOT, 1, self._key, str(self._gap_ms))
        self._sleep(int(wait_ms) / 1000)


def post_json(
    client: httpx.Client,
    url: str,
    body: dict[str, Any],
    limiter: RateLimiter,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Send one request. Try again if the problem is likely to pass, and only then.

    A timeout or a "server busy" answer often works a moment later. A refused password never
    does, so repeating it would only waste requests.
    """
    problem = ""
    for backoff in (*RETRY_WAITS, None):
        limiter.wait()
        asked_to_wait = 0.0
        try:
            response = client.post(url, json=body)
        except httpx.TransportError as error:
            problem = f"could not connect ({type(error).__name__})"
        else:
            if response.is_success:
                try:
                    return response.json()
                except ValueError:
                    raise SourceError("the answer was not valid JSON") from None
            problem = f"HTTP {response.status_code}"
            if response.status_code in (401, 403):
                raise SourceError(f"{problem}: access refused, check the API token")
            if response.status_code != 429 and response.status_code < 500:
                raise SourceError(problem)
            asked_to_wait = _retry_after(response)
            if asked_to_wait > LONGEST_WAIT:
                break  # Do not block a worker for this long. The next scheduled run tries again.
        if backoff is not None:
            # The random part stops many jobs that failed together from retrying together.
            pause = max(backoff + random.uniform(0, 0.5), asked_to_wait)  # noqa: S311
            logger.warning("Request failed: %s. Trying again in %.1f s", problem, pause)
            sleep(pause)
    raise SourceError(problem)


def _retry_after(response: httpx.Response) -> float:
    try:
        return float(response.headers.get("Retry-After", 0))
    except ValueError:  # The header may also hold a date. Our own waits are good enough then.
        return 0.0
