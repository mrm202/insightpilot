from celery import Task
from typing import Any, Dict, Optional
from datetime import datetime, timedelta

from database.session import SessionLocal
from nlp_interface.models import NLPQueryTask, NLPQueryTaskStatus
from nlp_interface.service import NLPService
from utils.logger import logger
from celery_app import celery_app


class DatabaseTask(Task):
    """Base task that provides a lazily-created SQLAlchemy session."""

    _db = None

    @property
    def db(self):
        if self._db is None:
            self._db = SessionLocal()
        return self._db

    def after_return(self, *args, **kwargs):
        if self._db is not None:
            self._db.close()
            self._db = None


@celery_app.task(
    bind=True,
    base=DatabaseTask,
    name="tasks.nlp_query_tasks.process_nlp_query_task",
)
def process_nlp_query_task(
    self,
    user_id: str,
    session_id: str,
    query_text: str,
    turn_count: int = 0,
) -> Dict[str, Any]:
    """
    Background Celery task that runs the NLP LangGraph agent and persists
    the assistant response.  The user message is already saved by the router
    before this task is enqueued.
    """
    task_record = (
        self.db.query(NLPQueryTask)
        .filter(NLPQueryTask.id == self.request.id)
        .first()
    )

    try:
        # Mark as PROCESSING
        if task_record:
            task_record.status = NLPQueryTaskStatus.PROCESSING
            task_record.started_at = datetime.utcnow()
            task_record.current_step = "Running AI agent..."
            self.db.commit()

        logger.info(
            f"[NLP task {self.request.id}] Processing query for user {user_id}, "
            f"session {session_id}"
        )

        service = NLPService(self.db)

        result = service.execute_query_for_task(
            user_id=user_id,
            session_id=session_id,
            query_text=query_text,
            turn_count=turn_count,
        )

        if task_record:
            task_record.status = NLPQueryTaskStatus.COMPLETED
            task_record.completed_at = datetime.utcnow()
            task_record.progress = 100
            task_record.current_step = "Completed"
            task_record.result = result
            self.db.commit()

        logger.info(f"[NLP task {self.request.id}] Completed successfully")
        return result

    except Exception as e:
        logger.error(
            f"[NLP task {self.request.id}] Failed: {e}", exc_info=True
        )
        if task_record:
            task_record.status = NLPQueryTaskStatus.FAILED
            task_record.completed_at = datetime.utcnow()
            task_record.error_message = str(e)
            self.db.commit()
        raise


@celery_app.task(name="tasks.nlp_query_tasks.cleanup_old_nlp_tasks")
def cleanup_old_nlp_tasks(days: int = 30) -> Dict[str, Any]:
    """Delete NLPQueryTask records older than `days` days."""
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(days=days)
        deleted = (
            db.query(NLPQueryTask)
            .filter(NLPQueryTask.created_at < cutoff)
            .delete()
        )
        db.commit()
        logger.info(f"[NLP cleanup] Deleted {deleted} old NLP query task records")
        return {"deleted": deleted}
    except Exception as e:
        db.rollback()
        logger.error(f"[NLP cleanup] Failed: {e}", exc_info=True)
        raise
    finally:
        db.close()
