"""Background worker setup.

Three separate programs take part:
  beat    the clock. It puts jobs on the queue at set times and never runs them itself.
  Redis   the queue. It holds jobs until a worker is free.
  worker  takes jobs off the queue and runs them.
"""

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery("eaudeprice", broker=settings.redis_url, include=["app.worker.tasks"])
celery_app.conf.update(
    timezone="UTC",
    # Results are saved to Postgres by the jobs themselves, so Celery need not store them.
    task_ignore_result=True,
    # Remove a job from the queue after it finishes, not when it starts, so a crash does not
    # lose it. The job may then run twice, which is why every job must be idempotent.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Take one job at a time instead of reserving several behind a slow one.
    worker_prefetch_multiplier=1,
    task_soft_time_limit=300,
    task_time_limit=330,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "heartbeat": {
            "task": "system.heartbeat",
            "schedule": 60.0,
            # Drop old heartbeats rather than running a backlog after downtime.
            "options": {"expires": 50},
        },
        # Looks every minute for stores whose hourly turn has come. Each store has its own
        # interval in the database, so adding a store needs no change here.
        "queue-due-stores": {
            "task": "prices.queue_due_stores",
            "schedule": 60.0,
            "options": {"expires": 50},
        },
    },
)
