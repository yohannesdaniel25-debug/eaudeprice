"""Shared Redis client. The cache-aside helpers get built on top of this later."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from redis import Redis

from app.config import get_settings


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


RedisDep = Annotated[Redis, Depends(get_redis)]
