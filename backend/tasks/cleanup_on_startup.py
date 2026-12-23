from celery_app import celery_app
from database.session import SessionLocal
from core_data_transformation.models import IngestionTask, IngestionTaskStatus
from interactive_dashboard.models import DashboardCreationTask, DashboardTaskStatus
from nlp_interface.models import NLPQueryTask, NLPQueryTaskStatus
from utils.config import get_settings
from utils.logger import logger
import redis
from datetime import datetime, timedelta
from contextlib import contextmanager

# Get settings
settings = get_settings()

@contextmanager
def startup_lock(lock_key: str, timeout: int = 300):
    """
    Redis-based distributed lock for startup tasks
    """
    
    # Parse the URL and create connection without explicit SSL param
    redis_client = redis.from_url(
        settings.celery_broker_url,
        decode_responses=True
        # Don't specify ssl parameter - let redis-py auto-detect from URL
    )
    
    lock = None
    acquired = False
    
    try:
        lock = redis_client.lock(lock_key, timeout=timeout)
        acquired = lock.acquire(blocking=False)
        yield acquired
    finally:
        if acquired and lock:
            try:
                lock.release()
            except Exception:
                pass
        redis_client.close()

@celery_app.task(
    name="tasks.cleanup_on_startup.cleanup_on_startup",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3, "countdown": 30},
)
def cleanup_on_startup():
    """
    Cleanup stuck tasks on worker startup.
    Handles both ingestion tasks and dashboard creation tasks.
    """
    with startup_lock("ingestion-startup-cleanup") as acquired:
        if not acquired:
            logger.info("Startup cleanup already executed by another worker")
            return "Startup cleanup already executed"

        db = SessionLocal()
        try:
            # Clean up stuck ingestion tasks
            stuck_ingestion = (
                db.query(IngestionTask)
                .filter(IngestionTask.status == IngestionTaskStatus.PROCESSING)
                .all()
            )

            for task in stuck_ingestion:
                task.status = IngestionTaskStatus.FAILED
                task.error_message = "Worker restarted during processing"
                logger.warning(f"Recovered stuck ingestion task: {task.id}")

            # Clean up stuck dashboard creation tasks
            stuck_dashboard = (
                db.query(DashboardCreationTask)
                .filter(DashboardCreationTask.status == DashboardTaskStatus.PROCESSING)
                .all()
            )

            for task in stuck_dashboard:
                task.status = DashboardTaskStatus.FAILURE
                task.error_message = "Worker restarted during dashboard creation"
                logger.warning(f"Recovered stuck dashboard task: {task.id}")

            # Also mark PENDING tasks that are older than 1 hour as failed
            one_hour_ago = datetime.utcnow() - timedelta(hours=1)
            
            stale_ingestion = (
                db.query(IngestionTask)
                .filter(
                    IngestionTask.status == IngestionTaskStatus.PENDING,
                    IngestionTask.created_at < one_hour_ago
                )
                .all()
            )
            
            for task in stale_ingestion:
                task.status = IngestionTaskStatus.FAILED
                task.error_message = "Task abandoned - pending for over 1 hour"
                logger.warning(f"Marked stale ingestion task as failed: {task.id}")
            
            stale_dashboard = (
                db.query(DashboardCreationTask)
                .filter(
                    DashboardCreationTask.status == DashboardTaskStatus.PENDING,
                    DashboardCreationTask.created_at < one_hour_ago
                )
                .all()
            )
            
            for task in stale_dashboard:
                task.status = DashboardTaskStatus.FAILURE
                task.error_message = "Task abandoned - pending for over 1 hour"
                logger.warning(f"Marked stale dashboard task as failed: {task.id}")

            # Clean up stuck NLP query tasks (PROCESSING → FAILED)
            stuck_nlp = (
                db.query(NLPQueryTask)
                .filter(NLPQueryTask.status == NLPQueryTaskStatus.PROCESSING)
                .all()
            )
            for task in stuck_nlp:
                task.status = NLPQueryTaskStatus.FAILED
                task.error_message = "Worker restarted during processing"
                logger.warning(f"Recovered stuck NLP query task: {task.id}")

            # Mark stale PENDING NLP tasks (>1 hour) as FAILED
            stale_nlp = (
                db.query(NLPQueryTask)
                .filter(
                    NLPQueryTask.status == NLPQueryTaskStatus.PENDING,
                    NLPQueryTask.created_at < one_hour_ago,
                )
                .all()
            )
            for task in stale_nlp:
                task.status = NLPQueryTaskStatus.FAILED
                task.error_message = "Task abandoned - pending for over 1 hour"
                logger.warning(f"Marked stale NLP query task as failed: {task.id}")

            db.commit()
            total_recovered = (
                len(stuck_ingestion) +
                len(stuck_dashboard) +
                len(stale_ingestion) +
                len(stale_dashboard) +
                len(stuck_nlp) +
                len(stale_nlp)
            )

            logger.info(
                f"Startup cleanup complete: "
                f"Ingestion tasks (stuck: {len(stuck_ingestion)}, stale: {len(stale_ingestion)}), "
                f"Dashboard tasks (stuck: {len(stuck_dashboard)}, stale: {len(stale_dashboard)}), "
                f"NLP tasks (stuck: {len(stuck_nlp)}, stale: {len(stale_nlp)})"
            )

            return {
                "message": "Startup cleanup completed",
                "ingestion_tasks_recovered": len(stuck_ingestion) + len(stale_ingestion),
                "dashboard_tasks_recovered": len(stuck_dashboard) + len(stale_dashboard),
                "nlp_tasks_recovered": len(stuck_nlp) + len(stale_nlp),
                "total_recovered": total_recovered
            }

        except Exception as e:
            db.rollback()
            logger.error(f"Startup cleanup failed: {str(e)}", exc_info=True)
            raise
        
        finally:
            db.close()
