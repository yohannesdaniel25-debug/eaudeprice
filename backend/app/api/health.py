"""Health checks, used by hosting platforms and uptime monitors."""

import logging
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel
from redis import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.cache import RedisDep
from app.db import SessionDep
from app.worker.heartbeat import HEARTBEAT_KEY

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)

Status = Literal["ok", "unavailable"]


class Health(BaseModel):
    status: Status


class Readiness(Health):
    database: Status
    redis: Status
    # When the background worker last ran its heartbeat job. None means it is not running.
    # This does not affect the status, because the site can serve pages without a worker.
    worker_last_seen: str | None


@router.get("", operation_id="health")
def liveness() -> Health:
    """The process is up. If this fails, the platform should restart the container."""
    return Health(status="ok")


@router.get("/ready", operation_id="ready", responses={503: {"model": Readiness}})
def readiness(session: SessionDep, redis: RedisDep, response: Response) -> Readiness:
    """The process can do its job. If this fails, stop sending traffic, but do not restart."""
    heartbeat: str | None = None

    def ping_redis() -> None:
        nonlocal heartbeat
        value = redis.get(HEARTBEAT_KEY)
        heartbeat = value if isinstance(value, str) else None

    database = _check("database", lambda: session.execute(text("SELECT 1")))
    cache = _check("redis", ping_redis)
    ready = database == cache == "ok"
    if not ready:
        response.status_code = 503
    return Readiness(
        status="ok" if ready else "unavailable",
        database=database,
        redis=cache,
        worker_last_seen=heartbeat,
    )


def _check(name: str, probe: Callable[[], object]) -> Status:
    try:
        probe()
    except (SQLAlchemyError, RedisError):
        # Log the details privately. The response must not reveal hosts or credentials.
        logger.exception("Health check failed: %s", name)
        return "unavailable"
    return "ok"
