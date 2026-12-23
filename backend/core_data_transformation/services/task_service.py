from sqlalchemy.orm import Session
from ..models import IngestionTask, IngestionTaskStatus
from ..schemas import IngestionTaskCreate, IngestionTaskResponse
from datetime import datetime, timezone
from typing import Optional, List
from utils import logger


class TaskService:
    """Service for managing ingestion tasks"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_task(self, task_data: IngestionTaskCreate) -> IngestionTask:
        """Create a new ingestion task"""
        task = IngestionTask(
            file_name=task_data.file_name,
            file_url=task_data.file_url,
            file_size_bytes=task_data.file_size_bytes,
            source_type=task_data.source_type,
            source_system=task_data.source_system,
            business_unit=task_data.business_unit,
            user_id=task_data.user_id,
            status=IngestionTaskStatus.PENDING,
            metadata=task_data.metadata,
            max_retries=task_data.max_retries,
            created_at=datetime.now(timezone.utc)
        )
        
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        
        logger.info(f"Created task {task.task_id} for file {task.file_name}")
        return task
    
    def get_task_by_id(self, task_id: str) -> Optional[IngestionTask]:
        """Get task by task_id (UUID)"""
        return self.db.query(IngestionTask).filter(
            IngestionTask.task_id == task_id
        ).first()
    
    def get_task_by_celery_id(self, celery_task_id: str) -> Optional[IngestionTask]:
        """Get task by Celery task ID"""
        return self.db.query(IngestionTask).filter(
            IngestionTask.celery_task_id == celery_task_id
        ).first()
    
    def get_user_tasks(self, user_id: int, limit: int = 50, 
                       status: Optional[IngestionTaskStatus] = None) -> List[IngestionTask]:
        """Get tasks for a specific user"""
        query = self.db.query(IngestionTask).filter(
            IngestionTask.user_id == user_id
        )
        
        if status:
            query = query.filter(IngestionTask.status == status)
        
        return query.order_by(IngestionTask.created_at.desc()).limit(limit).all()
    
    def update_task_status(self, task_id: str, status: IngestionTaskStatus, 
                          **kwargs) -> Optional[IngestionTask]:
        """Update task status and other fields"""
        task = self.get_task_by_id(task_id)
        if not task:
            return None
        
        task.status = status
        
        if status == IngestionTaskStatus.QUEUED:
            task.queued_at = datetime.now(timezone.utc)
        elif status == IngestionTaskStatus.PROCESSING:
            task.started_at = datetime.now(timezone.utc)
        elif status in [IngestionTaskStatus.COMPLETED, IngestionTaskStatus.FAILED, IngestionTaskStatus.CANCELLED]:
            task.completed_at = datetime.now(timezone.utc)
        
        # Update additional fields
        for key, value in kwargs.items():
            if hasattr(task, key) and value is not None:
                setattr(task, key, value)
        
        self.db.commit()
        self.db.refresh(task)
        
        return task
    
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or queued task"""
        task = self.get_task_by_id(task_id)
        if not task or task.is_terminal_state:
            return False
        
        task.status = IngestionTaskStatus.CANCELLED
        task.completed_at = datetime.now(timezone.utc)
        self.db.commit()
        
        # Also revoke the Celery task if it exists
        if task.celery_task_id:
            from celery_app import celery_app
            celery_app.control.revoke(task.celery_task_id, terminate=True)
        
        return True
    
    def retry_failed_task(self, task_id: str) -> Optional[str]:
        """Retry a failed task"""
        task = self.get_task_by_id(task_id)
        if not task or not task.can_retry:
            return None
        
        task.retry_count += 1
        task.status = IngestionTaskStatus.PENDING
        task.error_message = None
        task.error_details = None
        self.db.commit()
        
        return task.task_id