# core_data_transformation/router.py
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import base64
import pandas as pd
import math
import tempfile
import os
import httpx

from database.session import get_db
from auth.models import User
from urllib.parse import urlparse
from utils import logger
from utils.dependencies import get_current_user
from utils.gdrive import gdrive_to_direct, download_file
from .models import DataIngestionLog, DataSource, IngestionTaskStatus
from .schemas import (
    DataSourceCreate, DataSourceResponse, DataSourceType, DataUploadRequest,
    IngestionResult, DataIngestionStatus,
    APIIngestionRequest,
    IngestionTaskResponse, IngestionTaskCreate,
)
from .service import CoreDataTransformationService
from .services.data_ingestion_service import DataIngestionService
from .services.excel_parser import parse_customers, parse_invoices, parse_ar, parse_suppliers, parse_payables, parse_purchase_register
from .services.financial_seed import seed_financial_data
from .services.task_service import TaskService
from tasks.ingestion_tasks import ingest_data_task

router = APIRouter(prefix="/core-data", tags=["Core Data Transformation"])

@router.post("/ingest/file-upload", response_model=IngestionTaskResponse, status_code=202)
async def ingest_data_file_upload(
    file_url: str,
    source_system: Optional[str] = None,
    business_unit: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Fetch file from URL and queue for async ingestion. Returns 202 Accepted with task information for status tracking
    """
    try:
        # Validate URL format
        parsed_url = urlparse(file_url)
        if not all([parsed_url.scheme, parsed_url.netloc]):
            raise HTTPException(status_code=400, detail="Invalid URL format")
        
        # Extract filename
        file_name = parsed_url.path.split("/")[-1]
        if not file_name:
            file_name = "uploaded_file"
        
        # Validate file extension
        allowed_extensions = {'.xlsx', '.xls', '.csv'}
        file_extension = f".{file_name.split('.')[-1].lower()}" if '.' in file_name else None
        
        if not file_extension or file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File type not supported. Allowed: {', '.join(allowed_extensions)}"
            )

        # Use httpx for async HTTP requests with streaming
        timeout = httpx.Timeout(60.0, connect=10.0)  # 60s read, 10s connect
        limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
        
        async with httpx.AsyncClient(timeout=timeout, limits=limits, follow_redirects=True) as client:
            # First, make a HEAD request to check file size
            try:
                head_response = await client.head(file_url)
                content_length = head_response.headers.get('content-length')
                
                # Set a reasonable max file size (e.g., 100MB)
                MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
                if content_length and int(content_length) > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large. Maximum size: {MAX_FILE_SIZE / (1024*1024):.0f}MB"
                    )
            except httpx.HTTPStatusError:
                # HEAD request not supported, continue with GET
                pass
            
            # Stream the file content
            response = await client.get(file_url)
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=400,
                    detail=f"Failed to fetch file from URL. Status: {response.status_code}"
                )
            
            # Get content; Read content in chunks to avoid memory issues
            content = response.content
            
            # Additional validation: check actual content size
            actual_size = len(content)
            MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
            if actual_size > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"File too large. Maximum size: {MAX_FILE_SIZE / (1024*1024):.0f}MB"
                )
            
            file_size_bytes = actual_size

        # Determine source type
        source_type = (
            DataSourceType.EXCEL if file_extension in ['.xlsx', '.xls'] 
            else DataSourceType.CSV
        )

        # Set defaults
        actual_source_system = source_system or "URL_Upload"
        actual_business_unit = business_unit or "Default"

        # Create task record in database
        task_service = TaskService(db)
        task_create = IngestionTaskCreate(
            file_name=file_name,
            file_url=file_url,
            file_size_bytes=file_size_bytes,
            source_type=source_type.value,
            source_system=actual_source_system,
            business_unit=actual_business_unit,
            user_id=current_user.id,
            metadata={
                "file_extension": file_extension,
                "original_url": file_url
            }
        )
        
        task = task_service.create_task(task_create)
        
        # Prepare request data for Celery task
        request_data = {
            "file_name": file_name,
            "file_content_b64": base64.b64encode(content).decode('utf-8'),
            "source_type": source_type.value,
            "source_system": actual_source_system,
            "business_unit": actual_business_unit,
            "user_id": current_user.id
        }
        
        celery_task = ingest_data_task.apply_async(
            args=[task.id, request_data],
        )
        
        # Update task with Celery task ID and status
        task = task_service.update_task_status(
            task.task_id,
            IngestionTaskStatus.QUEUED,
            celery_task_id=celery_task.id
        )
        
        logger.info(
            f"Task {task.task_id} queued for ingestion. "
            f"Celery task ID: {celery_task.id}, File: {file_name}"
        )
        
        # Return task information
        return IngestionTaskResponse.model_validate(task)

    except httpx.TimeoutException:
        logger.error(f"Timeout while fetching file from URL {file_url}")
        raise HTTPException(
            status_code=504,
            detail="Request timeout while fetching file"
        )
    except httpx.HTTPError as e:
        logger.error(f"HTTP error fetching file from URL {file_url}: {e}", exc_info=True)
        raise HTTPException(
            status_code=400,
            detail=f"Failed to fetch file: {str(e)}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to queue ingestion task for URL {file_url}: {e}", exc_info=True)
        if 'task' in locals() and task:
            try:
                task_service.update_task_status(
                    task.task_id,
                    IngestionTaskStatus.FAILED,
                    error_message=f"Failed to queue task: {str(e)}"
                )
            except Exception as cleanup_error:
                logger.error(f"Failed to cleanup task: {cleanup_error}")
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to queue ingestion task: {str(e)}"
        )

# # Helper function
# def _ingest_uploaded_file(request: DataUploadRequest) -> IngestionResult:
#     """Helper function to run ingestion with its own database session"""
#     from database.session import SessionLocal
#     # Create a new session for this thread
#     with SessionLocal() as db:  # Use your session factory
#         data_ingestion_service = DataIngestionService(db)
#         return data_ingestion_service.ingest_data(request)

@router.get("/ingest/tasks/{task_id}", response_model=IngestionTaskResponse)
async def get_task_status(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Get the status of an ingestion task
    """
    task_service = TaskService(db)
    task = task_service.get_task_by_id(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if user owns this task
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this task")
    
    return IngestionTaskResponse.model_validate(task)


@router.get("/ingest/tasks", response_model=list[IngestionTaskResponse])
async def get_user_tasks(
    limit: int = 50,
    status: Optional[IngestionTaskStatus] = None,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Get all tasks for the current user
    """
    task_service = TaskService(db)
    tasks = task_service.get_user_tasks(
        user_id=current_user.id,
        limit=limit,
        status=status
    )
    
    return [IngestionTaskResponse.model_validate(task) for task in tasks]


@router.post("/ingest/tasks/{task_id}/cancel", response_model=IngestionTaskResponse)
async def cancel_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Cancel a pending or queued task
    """
    task_service = TaskService(db)
    task = task_service.get_task_by_id(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this task")
    
    if task.is_terminal_state:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot cancel task in {task.status.value} state"
        )
    
    success = task_service.cancel_task(task_id)
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to cancel task")
    
    # Refresh to get updated state
    task = task_service.get_task_by_id(task_id)
    return IngestionTaskResponse.model_validate(task)


@router.post("/ingest/tasks/{task_id}/retry", response_model=IngestionTaskResponse)
async def retry_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Retry a failed task
    """
    task_service = TaskService(db)
    task = task_service.get_task_by_id(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to retry this task")
    
    if not task.can_retry:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot retry task. Status: {task.status.value}, "
                   f"Retries: {task.retry_count}/{task.max_retries}"
        )
    
    # Get the original request data from metadata or reconstruct it
    # You might need to fetch the file again or store it temporarily
    raise HTTPException(
        status_code=501,
        detail="Retry functionality requires file content to be stored. "
               "Please re-upload the file instead."
    )

@router.post("/ingest/file", response_model=IngestionResult)
async def ingest_data_file(
    file: UploadFile = File(...),
    source_system: Optional[str] = None,
    business_unit: Optional[str] = None,
    db: Session = Depends(get_db),
    # [Fix] Ensure we get the User object, not just a string
    current_user: User = Depends(get_current_user)
):
    """
    Ingest data from uploaded file (Excel or CSV)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    allowed_extensions = {'.xlsx', '.xls', '.csv'}
    file_extension = f".{file.filename.split('.')[-1].lower()}"
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type not supported. Allowed: {allowed_extensions}"
        )

    # Determine source type based on extension
    source_type = DataSourceType.EXCEL if file_extension in ['.xlsx', '.xls'] else DataSourceType.CSV

    try:
        content = await file.read()
        actual_source_system = source_system or "Manual_Upload"
        actual_business_unit = business_unit or "Default"

        request = DataUploadRequest(
            file_name=file.filename,
            file_content=content,
            source_type=source_type,
            source_system=actual_source_system, 
            business_unit=actual_business_unit,
            # [Fix] Pass the authenticated user's ID
            user_id=current_user.id
        )

        # service = CoreDataTransformationService(db)
        data_ingestion_service = DataIngestionService(db)
        result = data_ingestion_service.ingest_data(request)
        return result

    except Exception as e:
        logger.error(f"Failed to ingest file {file.filename}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Data ingestion failed: {str(e)}"
        )

@router.get("/ai-enhanced/workflow-status/{log_id}")
async def get_workflow_status(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get status of AI-enhanced workflow"""
    try:
        return {"status": "completed", "log_id": log_id}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Workflow log not found: {e}")

@router.post("/ingest/api")
async def ingest_data_from_api(
    request: APIIngestionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Ingest data from ERP/CRM API
    """
    try:
        return {
            "message": "API ingestion initiated",
            "endpoint": request.endpoint,
            "status": "processing"
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"API ingestion failed: {str(e)}"
        )

@router.get("/ingestion/status/{log_id}", response_model=DataIngestionStatus)
def get_ingestion_status(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Get status of data ingestion process
    """
    service = CoreDataTransformationService(db)
    try:
        return service.get_ingestion_status(log_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/ingestion/logs")
def get_ingestion_logs(
    skip: int = 0,
    limit: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)  # Ensure proper type hint
):
    """ Get data ingestion logs """
    query = db.query(DataIngestionLog)
    
    # [Fix] Apply mandatory User ID filter
    query = query.filter(DataIngestionLog.user_id == current_user.id)
    
    if status:
        query = query.filter(DataIngestionLog.status == status)
    
    logs = query.order_by(DataIngestionLog.started_at.desc()).offset(skip).limit(limit).all()
    
    return {
        "logs": logs,
        "total": query.count(),
        "skip": skip,
        "limit": limit
    }

@router.post("/data-sources", response_model=DataSourceResponse)
def create_data_source(
    data_source: DataSourceCreate,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Create a new data source configuration
    """
    db_data_source = DataSource(
        **data_source.dict()
    )
    db.add(db_data_source)
    db.commit()
    db.refresh(db_data_source)
    return db_data_source

@router.get("/data-sources", response_model=List[DataSourceResponse])
def get_data_sources(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    Get all data sources
    """
    return db.query(DataSource).filter(DataSource.is_active == True).offset(skip).limit(limit).all()

@router.get("/data-quality/metrics")
def get_data_quality_metrics(
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get data quality metrics
    """
    service = CoreDataTransformationService(db)
    return service.get_data_quality_metrics(user_id=current_user.id)

@router.post("/synchronize/{source_id}")
def synchronize_data_source(
    source_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Manually trigger data synchronization for a source
    """
    data_source = db.query(DataSource).filter(DataSource.id == source_id).first()
    if not data_source:
        raise HTTPException(status_code=404, detail="Data source not found")
    
    # Trigger synchronization
    return {
        "message": f"Synchronization initiated for {data_source.name}",
        "source_id": source_id,
        "status": "processing"
    }
    
@router.get("/all-tables-dataframe")
def get_all_tables_as_dataframes(
    limit_per_table: int = 1000,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get data from all tables converted to pandas DataFrames
    Returns a list of DataFrames with table information
    """
    try:
        service = CoreDataTransformationService(db)
        # Pass user_id to enforce security
        all_data = service.get_all_tables_data(limit_per_table, user_id=current_user.id)
        
        dataframes_list = []
        
        for table_name, table_data in all_data.items():
            try:
                # Convert table data to DataFrame
                if table_data.get('data'):
                    df = pd.DataFrame(table_data['data'])
                    
                    # Convert DataFrame to dictionary for response with safe serialization
                    cleaned_data = []
                    for record in df.to_dict('records'):
                        clean_record = {}
                        for k, v in record.items():
                            if isinstance(v, (datetime, pd.Timestamp)):
                                clean_record[k] = v.isoformat()
                            elif isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                                clean_record[k] = None
                            elif hasattr(v, "item") and not isinstance(v, (str, bytes)):
                                try:
                                    clean_record[k] = v.item()
                                except Exception:
                                    clean_record[k] = v
                            else:
                                try:
                                    clean_record[k] = None if pd.isna(v) else v
                                except (TypeError, ValueError):
                                    clean_record[k] = v
                        cleaned_data.append(clean_record)

                    # Add table metadata (use cleaned rows to avoid NaN in JSON)
                    table_info = {
                        "table_name": table_name,
                        "dataframe_shape": df.shape,
                        "dataframe_columns": df.columns.tolist(),
                        "total_rows": table_data.get('total_rows', 0),
                        "schema_columns": list(table_data.get('schema', {}).keys()),
                        "sample_data": cleaned_data[:10]
                    }

                    dataframe_dict = {
                        "table_name": table_name,
                        "shape": df.shape,
                        "columns": df.columns.tolist(),
                        "data": cleaned_data,
                        "info": table_info
                    }
                    
                    dataframes_list.append(dataframe_dict)
                    
                else:
                    # Handle empty tables
                    dataframes_list.append({
                        "table_name": table_name,
                        "shape": (0, 0),
                        "columns": [],
                        "data": [],
                        "info": {
                            "table_name": table_name,
                            "dataframe_shape": (0, 0),
                            "dataframe_columns": [],
                            "total_rows": 0,
                            "schema_columns": list(table_data.get('schema', {}).keys()),
                            "sample_data": []
                        }
                    })
                
            except Exception as e:
                logger.error(f"Error processing table {table_name}: {e}")
                dataframes_list.append({
                    "table_name": table_name,
                    "error": str(e),
                    "shape": (0, 0),
                    "columns": [],
                    "data": []
                })
        
        return {
            "dataframes": dataframes_list,
            "total_tables": len(dataframes_list),
            "limit_per_table": limit_per_table,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting all tables as dataframes: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve tables as dataframes: {str(e)}"
        )

@router.get("/data-quality/overview")
def get_data_quality_overview(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get data quality overview for dashboard"""
    service = CoreDataTransformationService(db)
    return service.get_data_quality_metrics()

@router.get("/schema-evolution/report")
def get_schema_evolution_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get comprehensive schema evolution report"""
    try:
        service = CoreDataTransformationService(db)
        
        # Get all tables and their schemas, filtered by user
        all_tables_data = service.get_all_tables_data(limit_per_table=10, user_id=current_user.id)
        
        # Analyze schema changes across tables
        schema_analysis = {}
        evolution_events = []
        
        for table_name, table_data in all_tables_data.items():
            schema_analysis[table_name] = {
                "column_count": len(table_data.get('schema', {})),
                "sample_row_count": len(table_data.get('data', [])),
                "columns": list(table_data.get('schema', {}).keys())
            }
            
            # Detect evolved tables
            if '_evolved_' in table_name:
                evolution_events.append({
                    "table_name": table_name,
                    "type": "table_evolution",
                    "original_table": table_name.split('_evolved_')[0],
                    "timestamp": table_name.split('_evolved_')[1] if '_evolved_' in table_name else "unknown"
                })
        
        return {
            "schema_analysis": schema_analysis,
            "evolution_events": evolution_events,
            "total_tables": len(schema_analysis),
            "evolved_tables": len(evolution_events),
            "report_generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating schema evolution report: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate schema evolution report: {str(e)}"
        )

@router.get("/ingestion/{log_id}/changes")
def get_ingestion_changes_report(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get detailed report of changes made during data ingestion"""
    try:
        service = CoreDataTransformationService(db)
        changes_report = service.get_ingestion_changes_report(log_id)
        
        if "error" in changes_report:
            raise HTTPException(status_code=404, detail=changes_report["error"])
            
        return changes_report
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting ingestion changes report: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate changes report: {str(e)}"
        )

@router.get("/schema-evolution/report")
def get_schema_evolution_report(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """Get comprehensive schema evolution report"""
    try:
        service = CoreDataTransformationService(db)
        
        # Get all tables and their schemas
        all_tables_data = service.get_all_tables_data(limit_per_table=10)
        
        # Analyze schema changes across tables
        schema_analysis = {}
        evolution_events = []
        
        for table_name, table_data in all_tables_data.items():
            schema_analysis[table_name] = {
                "column_count": len(table_data.get('schema', {})),
                "sample_row_count": len(table_data.get('data', [])),
                "columns": list(table_data.get('schema', {}).keys())
            }
            
            # Detect evolved tables
            if '_evolved_' in table_name:
                evolution_events.append({
                    "table_name": table_name,
                    "type": "table_evolution",
                    "original_table": table_name.split('_evolved_')[0],
                    "timestamp": table_name.split('_evolved_')[1] if '_evolved_' in table_name else "unknown"
                })
        
        return {
            "schema_analysis": schema_analysis,
            "evolution_events": evolution_events,
            "total_tables": len(schema_analysis),
            "evolved_tables": len(evolution_events),
            "report_generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating schema evolution report: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate schema evolution report: {str(e)}"
        )
    
@router.get("/tables/{table_name}/preview")
def get_table_preview(
    table_name: str,
    limit: int = 5,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get top N rows and shape for a specific table.
    """
    try:
        service = CoreDataTransformationService(db)
        # Pass user_id to enforce security
        return service.get_table_preview(table_name, limit, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching table preview: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
@router.get("/all-tables-data")
def get_all_tables_data(
    limit_per_table: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get data from all tables with configurable row limits"""
    try:
        service = CoreDataTransformationService(db)
        # Pass user_id to enforce security
        all_data = service.get_all_tables_data(limit_per_table, user_id=current_user.id)
        
        return {
            "tables_data": all_data,
            "total_tables": len(all_data),
            "limit_per_table": limit_per_table,
            "generated_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting all tables data: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve tables data: {str(e)}"
        )
    
@router.get("/entities/counts")
def get_entity_counts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get counts of entities in the unified database
    """
    service = CoreDataTransformationService(db)
    return service.get_entity_counts(user_id=current_user.id)

@router.get("/tables-with-data", response_model=List[Dict[str, Any]])
def get_tables_with_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Returns a list of tables that have at least one row owned by user."""
    service = CoreDataTransformationService(db)
    populated_tables = []
    
    # Use existing service method which respects user_id
    all_counts = service.get_entity_counts(user_id=current_user.id)
    
    for table_name, count in all_counts.items():
        if count > 0:
            populated_tables.append({
                "table_name": table_name,
                "row_count": count
            })
            
    return populated_tables


@router.post("/seed-financial-data")
async def seed_from_gdrive(
    db: Session = Depends(get_db),
):
    try:
        cust_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1iAuAkSy7kvcEDnuGXN8bL5A8XtXZSyt6/view"
            )
        )

        inv_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1PtAoDvD9l1ojOPYRGliK_I9XvaXeKdfv/view?usp=sharing"
            )
        )

        ar_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1dxg4LWEFdwImuRgfL4sKDOsDibaWUBd6/view"
            )
        )

        sup_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1eDcL2bpA8UweHAlNZM0Acpcs-D-ZP8AB/view?usp=sharing"
            )
        )

        # inventory_bytes = await download_file(
        #     gdrive_to_direct(
        #         "https://drive.google.com/file/d/1bRAiE0gKiOQs7g0AmGbmB6I9YRTYPuYI/view?usp=sharing"
        #     )
        # )

        pay_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1-6Z0-laat6NzrD01JoFAAqYkYZiRw3ji/view?usp=sharing"
            )
        )

        pur_bytes = await download_file(
            gdrive_to_direct(
                "https://drive.google.com/file/d/1AjTTWYHDJu8w442IJD4TzQUhr8Y20Xpd/view?usp=drive_link"
            )
        )

        # cogs_bytes = await download_file(
        #     gdrive_to_direct(
        #         "https://drive.google.com/file/d/100XW7sBfgsZ_efYwtgUDX3YaVygdtW4k/view?usp=sharing"
        #     )
        # )

        customers = parse_customers(cust_bytes)
        print("Parsed customers:", len(customers))
        invoices = parse_invoices(inv_bytes)
        print("Parsed invoices:", len(invoices))
        ar_rows = parse_ar(ar_bytes)
        print("Parsed accounts receivable:", len(ar_rows))
        sup_rows = parse_suppliers(sup_bytes)
        print("Parsed suppliers:", len(sup_rows))
        # inv_rows = parse_inventory(inventory_bytes)
        # print("Parsed inventory:", len(inv_rows))
        pay_rows = parse_payables(pay_bytes)
        print("Parsed accounts payable:", len(pay_rows))
        pur_rows = parse_purchase_register(pur_bytes)
        print("Parsed purchase register:", len(pur_rows))
        # cogs_rows = parse_cogs(cogs_bytes)
        # print("Parsed COGS entries:", cogs_rows)

        seed_financial_data(db, customers, invoices, ar_rows, sup_rows, pay_rows, pur_rows)
        db.flush()
        db.commit()

        return {
            "status": "success",
            "customers": len(customers),
            "invoices": len(invoices),
            "ar_rows": len(ar_rows),
            "suppliers": len(sup_rows),
            # "inventory": len(inv_rows),
            "payables": len(pay_rows),
            "purchase_register": len(pur_rows),
            # "cogs": len(cogs_rows),
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
