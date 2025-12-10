from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

# Create Celery app
celery_app = Celery(
    "proforma_parser",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.proforma_tasks",
        "app.tasks.notification_tasks",
        "app.tasks.cleanup_tasks",
    ],
)

# Base configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,       # 30 minutes (hard limit)
    task_soft_time_limit=25 * 60,  # 25 minutes (soft limit)
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    # Retry configuration (default per-task, можно переопределять в сигнатурах задач)
    task_default_retry_delay=60,   # 1 minute
    task_max_retries=3,
    # Result backend
    result_expires=3600,  # 1 hour
    # Если будешь использовать Redis Sentinel — раскомментируй и настрой:
    # result_backend_transport_options={
    #     "master_name": "mymaster",
    # },
    # Beat schedule
    beat_schedule={
        "cleanup-old-files": {
            "task": "app.tasks.cleanup_tasks.cleanup_old_files",
            "schedule": crontab(hour=2, minute=0),  # 2 AM daily
        },
        "cleanup-old-proformas": {
            "task": "app.tasks.cleanup_tasks.cleanup_old_proformas",
            "schedule": crontab(hour=3, minute=0),  # 3 AM daily
        },
        "send-daily-report": {
            "task": "app.tasks.notification_tasks.send_daily_report",
            "schedule": crontab(hour=9, minute=0),  # 9 AM daily
        },
    },
)

# Task routes (queues)
celery_app.conf.task_routes = {
    "app.tasks.proforma_tasks.*": {"queue": "proforma"},
    "app.tasks.notification_tasks.*": {"queue": "notifications"},
    "app.tasks.cleanup_tasks.*": {"queue": "maintenance"},
}


if __name__ == "__main__":
    celery_app.start()



