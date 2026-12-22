from datetime import UTC, datetime

from app.cache import get_redis
from app.worker.celery_app import celery_app
from app.worker.heartbeat import HEARTBEAT_KEY, HEARTBEAT_TTL_SECONDS


def heartbeat() -> None:
    """Prove that the scheduler, the queue and the worker all work, end to end."""
    get_redis().set(HEARTBEAT_KEY, datetime.now(UTC).isoformat(), ex=HEARTBEAT_TTL_SECONDS)


heartbeat_task = celery_app.task(name="system.heartbeat")(heartbeat)
