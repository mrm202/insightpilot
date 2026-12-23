from celery import Task
from celery_app import celery_app
from datetime import datetime, timezone, timedelta
from typing import Dict, Any
import traceback
import base64

from database.session import SessionLocal
from core_data_transformation.services.data_ingestion_service import DataIngestionService
from core_data_transformation.models import IngestionTask, IngestionTaskStatus
from core_data_transformation.schemas import DataUploadRequest, DataSourceType
from utils.logger import logger

class CallbackTask(Task):
    """Base task with database session management and callbacks"""
    
    def on_success(self, retval, task_id, args, kwargs):
        """Success callback"""
        logger.info(f"Task {task_id} completed successfully")
        self._update_task_status(task_id, IngestionTaskStatus.COMPLETED, result=retval)
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Failure callback"""
        logger.error(f"Task {task_id} failed: {exc}")
        error_details = {
            "exception": str(exc),
            "traceback": traceback.format_exc(),
            "args": str(args),
            "kwargs": str(kwargs)
        }
        self._update_task_status(
            task_id, 
            IngestionTaskStatus.FAILED, 
            error_message=str(exc),
            error_details=error_details
        )
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Retry callback"""
        logger.warning(f"Task {task_id} is being retried: {exc}")
        self._update_task_status(task_id, IngestionTaskStatus.RETRYING, error_message=str(exc))
    
    def _update_task_status(
        self,
        celery_task_id: str, 
        status: IngestionTaskStatus, 
        error_message: str = None, 
        error_details: Dict = None,
        result: Any = None
    ):
        """Update task status in database"""
        from database.session import engine
        
        db = SessionLocal()
        try:
            task = db.query(IngestionTask).filter(
                IngestionTask.celery_task_id == celery_task_id
            ).first()
            
            if task:
                task.status = status
                
                if status == IngestionTaskStatus.COMPLETED:
                    task.completed_at = datetime.now()
                    task.progress_percentage = 100.0
                    if result:
                        # Merge with existing result_summary instead of overwriting
                        if task.result_summary:
                            task.result_summary.update(result)
                        else:
                            task.result_summary = result
                
                if status == IngestionTaskStatus.FAILED:
                    task.completed_at = datetime.now()
                    task.error_message = error_message
                    task.error_details = error_details
                
                if status == IngestionTaskStatus.RETRYING:
                    task.retry_count += 1
                    task.error_message = error_message
                
                db.commit()
                logger.info(f"Updated task {celery_task_id} status to {status}")
        except Exception as e:
            logger.error(f"Failed to update task status: {e}")
            db.rollback()
        finally:
            db.close()
            engine.dispose()


@celery_app.task(
    bind=True, 
    base=CallbackTask, 
    name='tasks.ingestion_tasks.ingest_data_task',
    autoretry_for=(Exception,),
    retry_kwargs={'max_retries': 3, 'countdown': 60},
    time_limit=3600,
    soft_time_limit=3300
)
def ingest_data_task(self, task_db_id: int, request_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Celery task for data ingestion with progress tracking
    
    Args:
        task_db_id: Database ID of the IngestionTask record
        request_data: Dictionary containing DataUploadRequest data
    
    Returns:
        Dictionary with ingestion results
    """
    from database.session import engine
    
    db = SessionLocal()
    service_db = None
    task = None
    
    try:
        # Update task status to processing
        task = db.query(IngestionTask).filter(IngestionTask.id == task_db_id).first()
        if not task:
            raise ValueError(f"Task with id {task_db_id} not found")
        
        task.status = IngestionTaskStatus.PROCESSING
        task.started_at = datetime.now(timezone.utc)
        task.celery_task_id = self.request.id
        db.commit()
        
        logger.info(f"Starting ingestion task {task_db_id} - Celery ID: {self.request.id}")

        # Decode file content from base64
        try:
            file_content = base64.b64decode(request_data['file_content_b64'])
        except Exception as e:
            logger.warning(f"Base64 decode failed, using raw bytes: {e}")
            file_content = bytes(request_data.get('file_content', []))
        
        # Create DataUploadRequest
        upload_request = DataUploadRequest(
            file_name=request_data['file_name'],
            file_content=file_content,
            source_type=DataSourceType(request_data['source_type']),
            source_system=request_data.get('source_system'),
            business_unit=request_data.get('business_unit'),
            user_id=request_data['user_id']
        )

        # Progress update callback factory
        def create_progress_updater(task_obj, db_session, celery_task):
            """Factory to create progress updater with proper closure"""
            def update_progress(step: str, percentage: float, rows_processed: int = 0):
                try:
                    task_obj.current_step = step
                    task_obj.progress_percentage = min(percentage, 99.0)
                    task_obj.rows_processed = rows_processed
                    db_session.commit()
                    
                    celery_task.update_state(
                        state='PROGRESS',
                        meta={
                            'current_step': step,
                            'progress': percentage,
                            'rows_processed': rows_processed,
                            'task_id': task_db_id
                        }
                    )
                    logger.info(f"Progress: {step} - {percentage}% - {rows_processed} rows")
                except Exception as e:
                    logger.error(f"Failed to update progress: {e}")
            
            return update_progress

        progress_updater = create_progress_updater(task, db, self)

        # Initialize ingestion service with separate session
        service_db = SessionLocal()
        data_ingestion_service = DataIngestionService(service_db)
        
        # Perform ingestion with progress updates
        progress_updater("Initializing ingestion", 5)
        
        # Execute ingestion with progress callback
        result = data_ingestion_service.ingest_data(
            upload_request, 
            progress_callback=progress_updater
        )
        
        progress_updater("Finalizing results", 95)

        # Update task with final results
        task.rows_processed = result.rows_processed
        task.rows_succeeded = getattr(result, 'rows_succeeded', result.rows_inserted)
        task.rows_failed = getattr(result, 'rows_failed', 
                                   result.rows_processed - result.rows_inserted)
        task.ingestion_log_id = result.log_id
        
        # Build result summary
        result_summary = {
            "rows_processed": result.rows_processed,
            "rows_inserted": result.rows_inserted,
            "rows_succeeded": task.rows_succeeded,
            "rows_failed": task.rows_failed,
            "created_tables": result.created_tables if hasattr(result, 'created_tables') else [],
            "quality_score": result.quality_report.get('overall_score') if hasattr(result, 'quality_report') else None,
            "message": "Ingestion completed successfully",
            "duration_seconds": task.duration_seconds
        }
        
        task.result_summary = result_summary
        db.commit()
        
        logger.info(
            f"Completed ingestion task {task_db_id}: "
            f"{result.rows_inserted}/{result.rows_processed} rows inserted "
            f"in {task.duration_seconds:.2f}s"
        )

        return result_summary

    except Exception as e:
        logger.error(f"Error in ingestion task {task_db_id}: {e}", exc_info=True)
        raise
        
    finally:
        if service_db:
            try:
                service_db.close()
            except Exception:
                pass
        
        if db:
            try:
                db.close()
            except Exception:
                pass
        
        engine.dispose()
        
@celery_app.task(name='tasks.ingestion_tasks.cleanup_old_tasks')
def cleanup_old_tasks(days: int = 30):
    """
    Periodic task to clean up old completed/failed ingestion tasks
    
    Args:
        days: Number of days to retain tasks
    """
    db = SessionLocal()
    try:
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        deleted = db.query(IngestionTask).filter(
            IngestionTask.completed_at < cutoff_date,
            IngestionTask.status.in_([IngestionTaskStatus.COMPLETED, IngestionTaskStatus.FAILED, IngestionTaskStatus.CANCELLED])
        ).delete()
        
        db.commit()
        logger.info(f"Cleaned up {deleted} old ingestion tasks")
        return {"deleted": deleted}
    except Exception as e:
        logger.error(f"Failed to cleanup old tasks: {e}")
        db.rollback()
        raise
    finally:
        db.close()

@celery_app.task(name='tasks.ingestion_tasks.monitor_stuck_tasks')
def monitor_stuck_tasks():
    """
    Monitor and handle stuck tasks that have been processing too long
    """
    db = SessionLocal()
    try:
        # Find tasks that have been processing for more than 2 hours
        stuck_threshold = datetime.now(timezone.utc) - timedelta(hours=2)
        
        stuck_tasks = db.query(IngestionTask).filter(
            IngestionTask.status == IngestionTaskStatus.PROCESSING,
            IngestionTask.started_at < stuck_threshold
        ).all()
        
        for task in stuck_tasks:
            logger.warning(f"Found stuck task {task.id} (Celery: {task.celery_task_id})")
            
            # Try to revoke the Celery task
            if task.celery_task_id:
                try:
                    celery_app.control.revoke(task.celery_task_id, terminate=True)
                except Exception as e:
                    logger.error(f"Failed to revoke stuck task: {e}")
            
            # Update task status
            task.status = IngestionTaskStatus.FAILED
            task.completed_at = datetime.now(timezone.utc)
            task.error_message = "Task timed out after 2 hours"
            task.error_details = {"reason": "automatic_timeout"}
        
        if stuck_tasks:
            db.commit()
            logger.info(f"Marked {len(stuck_tasks)} stuck tasks as failed")
        
        return {"stuck_tasks_found": len(stuck_tasks)}
        
    except Exception as e:
        logger.error(f"Failed to monitor stuck tasks: {e}", exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()


@celery_app.task(name='tasks.ingestion_tasks.retry_failed_task')
def retry_failed_task(task_db_id: int) -> Dict[str, Any]:
    """
    Retry a failed task (useful for programmatic retries)
    
    Args:
        task_db_id: Database ID of the task to retry
    
    Returns:
        New task information
    """
    db = SessionLocal()
    try:
        task = db.query(IngestionTask).filter(IngestionTask.id == task_db_id).first()
        
        if not task:
            raise ValueError(f"Task {task_db_id} not found")
        
        if not task.can_retry:
            raise ValueError(
                f"Task cannot be retried. Status: {task.status}, "
                f"Retry count: {task.retry_count}/{task.max_retries}"
            )
        
        # Reset task for retry
        task.status = IngestionTaskStatus.QUEUED
        task.celery_task_id = None
        task.started_at = None
        task.completed_at = None
        task.progress_percentage = 0.0
        task.current_step = None
        task.error_message = None
        task.error_details = None
        task.queued_at = datetime.utcnow()
        
        db.commit()
        
        logger.info(f"Task {task_db_id} reset for retry (attempt {task.retry_count + 1})")
        
        return {
            "task_id": task.task_id,
            "status": "queued_for_retry",
            "retry_count": task.retry_count
        }
        
    except Exception as e:
        logger.error(f"Failed to retry task {task_db_id}: {e}", exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()