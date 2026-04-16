"""
Celery application configuration for background task processing.
"""
from celery import Celery
from celery.signals import setup_logging

from app.core.config import get_settings

settings = get_settings()

# Create Celery app
celery_app = Celery(
    "email_automation",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],  # Include tasks module
)

# Celery configuration
celery_app.conf.update(
    # Task serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # Timezone settings
    timezone="UTC",
    enable_utc=True,
    
    # Task execution settings
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max per task
    task_soft_time_limit=240,  # Soft limit 4 minutes
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_backend_max_results=100,
    
    # Worker settings
    worker_prefetch_multiplier=1,  # One task at a time per worker
    worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks
    
    # Retry settings
    task_default_retry_delay=60,  # 1 minute initial delay
    task_max_retries=3,
    
    # Beat schedule (periodic tasks)
    beat_schedule={
        "send-weekly-schedule-emails": {
            "task": "app.workers.tasks.send_weekly_schedule_emails",
            "schedule": 604800.0,  # Weekly (7 days in seconds)
            # Alternative: Use crontab for specific day/time
            # "schedule": crontab(hour=9, minute=0, day_of_week="sun"),  # Every Sunday 9 AM
        },
        "process-event-engine": {
            "task": "app.workers.tasks.process_events_task",
            "schedule": 300.0,  # Every 5 minutes (300 seconds)
        },
    },
    beat_schedule_filename="celerybeat-schedule",
)


@setup_logging.connect
def setup_celery_logging(**kwargs):
    """Setup logging configuration for Celery."""
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def get_celery_app():
    """Return configured Celery application."""
    return celery_app
