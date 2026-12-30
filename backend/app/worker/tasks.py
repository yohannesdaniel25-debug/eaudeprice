import logging
from datetime import UTC, datetime

from app.cache import get_redis
from app.db import get_engine, get_session_factory
from app.models import StoreFeed
from app.services.price_refresh import refresh_store
from app.services.refresh_schedule import GIVE_UP_AFTER, queue_due_stores
from app.sources.registry import open_source
from app.worker.celery_app import celery_app
from app.worker.heartbeat import HEARTBEAT_KEY, HEARTBEAT_TTL_SECONDS

logger = logging.getLogger(__name__)


def heartbeat() -> None:
    """Prove that the scheduler, the queue and the worker all work, end to end."""
    get_redis().set(HEARTBEAT_KEY, datetime.now(UTC).isoformat(), ex=HEARTBEAT_TTL_SECONDS)


heartbeat_task = celery_app.task(name="system.heartbeat")(heartbeat)


def refresh_store_job(store_feed_id: int) -> None:
    sessions = get_session_factory()
    with sessions() as session:
        feed = session.get(StoreFeed, store_feed_id)
    if feed is None or not feed.enabled:
        return
    result = refresh_store(
        get_engine(), sessions, feed.id, lambda: open_source(feed.source, feed.source_store_id)
    )
    if result is None:
        logger.info("Store %s is already being refreshed", store_feed_id)
    else:
        logger.info("Refreshed store %s: %s", store_feed_id, dict(result.counts))


refresh_store_task = celery_app.task(
    name="prices.refresh_store", soft_time_limit=600, time_limit=630
)(refresh_store_job)


def queue_due_stores_job() -> None:
    with get_session_factory().begin() as session:
        queue_due_stores(
            session,
            # After this long the store is due again, so an older message must not run too.
            lambda feed_id: refresh_store_task.apply_async(
                args=[feed_id], expires=GIVE_UP_AFTER.total_seconds()
            ),
            datetime.now(UTC),
        )


queue_due_stores_task = celery_app.task(name="prices.queue_due_stores")(queue_due_stores_job)
