"""Decides when each store is refreshed next.

The plan lives in Postgres (store_feeds.next_run_at) and not in the queue. The queue can lose
or repeat a message without harm, because the next look at the table puts things right.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import StoreFeed

# A refresh is stopped after 10 minutes, so after 15 without a result the worker has crashed.
# The store then becomes due again.
GIVE_UP_AFTER = timedelta(minutes=15)
FIRST_RETRY = timedelta(minutes=5)

# Multiples of this number, ignoring the whole part, land far from each other. So any number
# of stores is spread over the hour, without moving the others when one is added.
GOLDEN_RATIO = 0.618033988749895


def next_slot(store_feed_id: int, interval_minutes: int, now: datetime) -> datetime:
    """The store's next fixed moment, such as 23 minutes past every hour."""
    interval = interval_minutes * 60
    # Whole seconds, because rounding errors could make a slot land just after itself.
    offset = int(store_feed_id * GOLDEN_RATIO % 1 * interval)
    periods = (int(now.timestamp()) - offset) // interval + 1
    return datetime.fromtimestamp(periods * interval + offset, UTC)


def queue_due_stores(session: Session, queue: Callable[[int], object], now: datetime) -> int:
    """Queue every store whose time has come. The caller commits after this returns.

    Queue first, commit second. A crash in between queues a store twice, which is harmless.
    The other order could mark a store as queued when it never was.
    """
    due = session.scalars(
        select(StoreFeed)
        .where(StoreFeed.enabled, StoreFeed.next_run_at <= now)
        .order_by(StoreFeed.next_run_at)
        # If two schedulers run by mistake, each skips the rows that the other one holds.
        .with_for_update(skip_locked=True)
    ).all()
    for feed in due:
        queue(feed.id)
        feed.next_run_at = now + GIVE_UP_AFTER
    return len(due)


def mark_success(feed: StoreFeed, started_at: datetime, feed_updated_at: datetime | None) -> None:
    feed.last_success_at = datetime.now(UTC)
    feed.feed_updated_at = feed_updated_at or feed.feed_updated_at
    feed.last_error = None
    feed.failures_in_a_row = 0
    feed.next_run_at = next_slot(feed.id, feed.interval_minutes, started_at)


def mark_failure(feed: StoreFeed, message: str) -> None:
    """Try again after 5, 10, 20 minutes and so on, but never later than the normal interval."""
    wait = min(
        FIRST_RETRY * 2 ** min(feed.failures_in_a_row, 10),
        timedelta(minutes=feed.interval_minutes),
    )
    feed.failures_in_a_row += 1
    feed.last_error = message[:500]
    feed.next_run_at = datetime.now(UTC) + wait
