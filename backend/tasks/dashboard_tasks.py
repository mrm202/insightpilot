from celery import Celery, Task
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import json
import asyncio
from datetime import datetime, timedelta

from auth.models import User
from database.session import SessionLocal
from interactive_dashboard.service import DashboardService
from interactive_dashboard.models import DashboardTaskStatus, DashboardCreationTask
from utils.logger import logger

from celery_app import celery_app

class DatabaseTask(Task):
    """Base task with database session management"""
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
    name="tasks.dashboard_tasks.create_dashboard_from_tables_task",
    # queue='dashboard'  # Add explicit queue
)
def create_dashboard_from_tables_task(
    self,
    user_id: int,
    table_names: List[str],
    query: Optional[str] = None,
    dashboard_name: Optional[str] = None,
    sample_size: int = 50000
) -> Dict[str, Any]:
    """
    Background task to create dashboard from database tables.
    """
    task_service = DashboardService(self.db)
    
    try:
        # Update status to PROCESSING
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.PROCESSING,
            progress=0,
            current_step='Initializing dashboard creation...'
        )
        
        service = DashboardService(self.db)
        
        # Get user object
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ValueError(f"User with ID {user_id} not found")
        
        # Step 1: Analyze constraints (25% progress)
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.PROCESSING,
            progress=10,
            current_step='Analyzing query constraints...'
        )
        
        constraints = {}
        if query:
            logger.info(f"Analyzing query constraints for: {query}")
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            constraints = loop.run_until_complete(
                service.analyze_query_constraints(query, table_names)
            )
            loop.close()
            logger.info(f"Generated SQL Constraints: {constraints}")
        
        # Step 2: Fetch data (50% progress)
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.PROCESSING,
            progress=30,
            current_step='Fetching data from tables...'
        )
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        data_map = loop.run_until_complete(
            service.get_data_from_db_selection(
                table_names=table_names,
                limit=sample_size,
                constraints=constraints
            )
        )
        loop.close()
        
        if not data_map:
            raise ValueError("Selected tables contain no data matching your criteria.")
        
        # Step 3: Create dashboard (75% progress)
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.PROCESSING,
            progress=60,
            current_step='Running AI analysis and generating visualizations...'
        )
        
        dashboard_name = dashboard_name or f"Analysis of {', '.join(table_names)}"
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(
            service.create_generated_dashboard(
                user=user,
                df=data_map,
                dashboard_name=dashboard_name,
                source_description=f"Tables: {', '.join(table_names)}",
                user_requirements=query,
                constraints=constraints
            )
        )
        loop.close()
        
        if "error" in result:
            raise ValueError(result["error"])
        
        # Step 4: Finalize (100% progress)
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.PROCESSING,
            progress=90,
            current_step='Finalizing dashboard...'
        )
        
        # Update task with final result
        final_result = {
            **result,
            "data_source_type": "database_tables",
            "message": "Dashboard created from selected tables.",
            "status": "completed"
        }
        
        task_service.update_task_result(
            task_id=self.request.id,
            result=final_result,
            dashboard_id=result.get("dashboard_id")
        )
        
        logger.info(f"Dashboard creation task {self.request.id} completed successfully")
        return final_result
        
    except Exception as e:
        logger.error(f"Background dashboard creation failed: {e}", exc_info=True)
        
        # Update task with error
        task_service.update_task_status(
            task_id=self.request.id,
            status=DashboardTaskStatus.FAILURE,
            error_message=str(e)
        )
        
        raise

@celery_app.task(bind=True, base=DatabaseTask, name="tasks.dashboard_tasks.cleanup_old_dashboard_tasks")
def cleanup_old_dashboard_tasks(self, days: int = 30):
    """
    Periodic task to clean up old completed/failed dashboard creation tasks.
    Runs daily via Celery Beat.
    
    Args:
        days: Delete tasks older than this many days
    """
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        # Delete old completed or failed tasks
        deleted_count = self.db.query(DashboardCreationTask).filter(
            DashboardCreationTask.created_at < cutoff_date,
            DashboardCreationTask.status.in_([DashboardTaskStatus.SUCCESS, DashboardTaskStatus.FAILURE])
        ).delete(synchronize_session=False)
        
        self.db.commit()
        
        logger.info(f"Cleaned up {deleted_count} old dashboard creation tasks (older than {days} days)")
        
        return {
            "message": "Cleanup completed",
            "deleted_count": deleted_count,
            "cutoff_date": cutoff_date.isoformat()
        }
        
    except Exception as e:
        self.db.rollback()
        logger.error(f"Failed to clean up old dashboard tasks: {e}", exc_info=True)
        raise