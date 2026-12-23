from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_ready
# from kombu import Queue, Exchange
import logging
import ssl
from utils.config import get_settings
from database import *
import database.registry  # noqa: F401 — registers all ORM models before configure_mappers()
from utils.logger import logger

# Suppress noisy HTTP request logs from external libraries
for _lib in ("httpx", "openai", "azure", "urllib3", "httpcore"):
    logging.getLogger(_lib).setLevel(logging.WARNING)

from sqlalchemy.orm import configure_mappers
configure_mappers()

# Get settings
settings = get_settings()

# Create Celery app
celery_app = Celery(
    "data_ingestion_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        'tasks.ingestion_tasks',
        'tasks.dashboard_tasks',
        'tasks.cleanup_on_startup',
        'tasks.nlp_query_tasks',
    ]
)

# Base Celery configuration (applies to all environments)
celery_config = {
    "task_serializer": "json",
    "accept_content": ["json"],
    "result_serializer": "json",
    "timezone": "UTC",
    "enable_utc": True,
    "task_track_started": True,
    "task_time_limit": 3600,
    "task_soft_time_limit": 3300,
    "worker_prefetch_multiplier": 1,
    "task_acks_late": True,
    "task_reject_on_worker_lost": True,
    "result_expires": 86400,
    "worker_enable_remote_control": False,

    # Broker behavior
    "broker_connection_retry_on_startup": True,
    "broker_connection_retry": True,
    "broker_heartbeat": 30,
    "broker_transport_options": {
        "retry_on_timeout": True,
        "global_keyprefix": "{celery}",
    },
}

# Apply SSL only outside development
if settings.environment != "development":
    celery_config.update(
        {
            "broker_use_ssl": {
                "ssl_cert_reqs": ssl.CERT_NONE,
            },
            "redis_backend_use_ssl": {
                "ssl_cert_reqs": ssl.CERT_NONE,
            },
        }
    )

# Update Celery config
celery_app.conf.update(celery_config)

# Periodic task schedule (Celery Beat)
celery_app.conf.beat_schedule = {
    # Clean up old completed ingestion tasks every day at 2 AM
    'cleanup-old-ingestion-tasks': {
        'task': 'tasks.ingestion_tasks.cleanup_old_tasks',
        'schedule': crontab(hour=2, minute=0),
        'args': (30,),  # Keep tasks for 30 days
    },
    # Clean up old completed dashboard tasks every day at 2:30 AM
    'cleanup-old-dashboard-tasks': {
        'task': 'tasks.dashboard_tasks.cleanup_old_dashboard_tasks',
        'schedule': crontab(hour=2, minute=30),
        'args': (30,),  # Keep tasks for 30 days
    },
    # Clean up old NLP query task records every day at 3:00 AM
    'cleanup-old-nlp-tasks': {
        'task': 'tasks.nlp_query_tasks.cleanup_old_nlp_tasks',
        'schedule': crontab(hour=3, minute=0),
        'args': (30,),  # Keep tasks for 30 days
    },
}

# Optional: Event monitoring
celery_app.conf.worker_send_task_events = True
celery_app.conf.task_send_sent_event = True

@worker_ready.connect
def run_startup_cleanup(sender=None, **kwargs):
    """
    Trigger one-time cleanup logic on worker startup.
    Actual de-duplication is handled inside the task via Redis lock.
    """
    try:

        logger.info("Celery worker ready → triggering startup cleanup task")

        result = celery_app.send_task(
            "tasks.cleanup_on_startup.cleanup_on_startup",
            countdown=2
        )

        logger.info(f"Cleanup task enqueued successfully: {result.id}")

    except Exception as e:
        logger.exception(f"Failed to enqueue startup cleanup task: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())