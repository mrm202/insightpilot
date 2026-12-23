from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Form, Query, BackgroundTasks
from fastapi.responses import JSONResponse, HTMLResponse
from datetime import datetime, timedelta
import pandas as pd
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import io
import json

from database.session import get_db
from .models import DashboardTaskStatus, DashboardCreationTask
from .services.html_export_service import DashboardExportService
from auth.models import User
from utils.dependencies import get_current_user
from utils.logger import logger
from .service import DashboardService
from .schemas import (
    TableSelectionRequest,
    DashboardTaskResponse,
    DashboardTaskListResponse,
    ColumnSelectionRequest,
    DashboardCreate, DashboardUpdate,
    SqlQueryRequest, TableSelectionRequest, UnifiedAnalysisResponse, DashboardListResponse, PaginatedResponse,
    ComponentDirectEdit, ComponentPromptEdit, ComponentPositionUpdate, BatchPositionUpdate,
    SaveLayoutRequest,
    DashboardChatMessage
)

from celery.result import AsyncResult
from celery_app import celery_app
from tasks.dashboard_tasks import create_dashboard_from_tables_task

router = APIRouter(prefix="/dashboards", tags=["Interactive Dashboards"])

@router.post("/test-sql")
async def test_sql_query(
    request: SqlQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Execute a raw SQL query for testing purposes.
    Returns:
    - 'first_row_dict': The first row of the result as a dictionary.
    - 'df_preview': The first 10 rows as a list of dictionaries (simulating a DataFrame).
    """
    try:
        # Security: Block destructive queries in this test endpoint
        query_upper = request.query.upper()
        if any(verb in query_upper for verb in ["DROP ", "DELETE ", "TRUNCATE ", "ALTER "]):
            raise HTTPException(status_code=400, detail="Destructive queries are not allowed in the test endpoint.")

        logger.info(f"Test SQL execution by {current_user.id}: {request.query}")
        
        # Execute Query
        result = db.execute(text(request.query))
        columns = list(result.keys())
        all_rows = result.fetchall()
        
        # Helper to make data JSON serializable (handle Decimals, Datetimes)
        def serialize_val(val):
            if hasattr(val, 'isoformat'):  # Datetime/Date
                return val.isoformat()
            if isinstance(val, (int, float, bool, str, type(None))):
                return val
            return str(val)  # Decimals, UUIDs, etc.

        # 1. Format First Row as Dict
        first_row_dict = {}
        if all_rows:
            first_row_dict = {
                col: serialize_val(val) 
                for col, val in zip(columns, all_rows[0])
            }

        # 2. Format First 10 Rows as 'DF' (List of Dicts)
        df_preview = []
        for row in all_rows[:10]:
            row_dict = {
                col: serialize_val(val)
                for col, val in zip(columns, row)
            }
            df_preview.append(row_dict)

        return JSONResponse(content={
            "first_row_dict": first_row_dict,
            "df_preview": df_preview,
            "total_rows_fetched": len(all_rows),
            "columns": columns,
            "status": "success"
        })

    except Exception as e:
        logger.error(f"Test SQL execution failed: {e}")
        return JSONResponse(
            status_code=400, 
            content={
                "error": str(e),
                "status": "failed"
            }
        )

@router.get("/database-schema", response_model=Dict[str, List[str]])
async def get_database_schema(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all tables and their columns to populate UI selectors.
    Returns: {"table_name": ["col1", "col2", ...], ...}
    """
    try:
        inspector = inspect(db.bind)
        schema = {}
        for table_name in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns(table_name)]
            schema[table_name] = columns
        return schema
    except Exception as e:
        logger.error(f"Failed to fetch DB schema: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve database schema")

@router.post("/analyze-tables", response_model=DashboardTaskResponse)
async def create_dashboard_from_tables(
    request: TableSelectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Initiates background dashboard creation from selected tables.
    Creates a task record and returns task information.
    """
    try:
        # Validate input
        if not request.table_names:
            raise HTTPException(status_code=400, detail="No tables selected")
        
        task_service = DashboardService(db)
        
        # Start the Celery task
        celery_task = celery_app.send_task(
            'tasks.dashboard_tasks.create_dashboard_from_tables_task',
            kwargs={
                'user_id': current_user.id,
                'table_names': request.table_names,
                'query': request.query,
                'dashboard_name': request.dashboard_name,
                'sample_size': request.sample_size or 50000
            },
            # queue='dashboard'  # Explicitly specify the queue
        )
        
        # Create task record in database
        task = task_service.create_task(
            task_id=celery_task.id,
            user_id=current_user.id,
            table_names=request.table_names,
            query=request.query,
            dashboard_name=request.dashboard_name,
            sample_size=request.sample_size or 50000
        )
        
        logger.info(f"Dashboard creation task {celery_task.id} started for user {current_user.id}")
        
        return DashboardTaskResponse.model_validate(task)
        
    except Exception as e:
        logger.error(f"Failed to start dashboard creation task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks/{task_id}", response_model=DashboardTaskResponse)
async def get_dashboard_task_status(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get the status of a dashboard creation task.
    Similar to ingestion task status endpoint.
    """
    task_service = DashboardService(db)
    task = task_service.get_task_by_id(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if user owns this task
    if task.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to view this task"
        )
    
    return DashboardTaskResponse.model_validate(task)


@router.get("/tasks", response_model=DashboardTaskListResponse)
async def get_user_dashboard_tasks(
    skip: int = 0,
    limit: int = 20,
    status: Optional[DashboardTaskStatus] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all dashboard creation tasks for the current user.
    Supports filtering by status.
    """
    task_service = DashboardService(db)
    
    tasks = task_service.get_user_tasks(
        user_id=current_user.id,
        limit=limit,
        offset=skip,
        status_filter=status
    )
    
    # Get total count for pagination
    total = db.query(DashboardCreationTask).filter(
        DashboardCreationTask.user_id == current_user.id
    ).count()
    
    return DashboardTaskListResponse(
        tasks=[DashboardTaskResponse.model_validate(t) for t in tasks],
        total=total,
        page=skip // limit + 1,
        page_size=limit
    )


@router.delete("/tasks/{task_id}")
async def delete_dashboard_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a dashboard creation task record.
    Only completed or failed tasks can be deleted.
    """
    task_service = DashboardService(db)
    task = task_service.get_task_by_id(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if task.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Not authorized to delete this task"
        )
    
    if task.status not in [DashboardTaskStatus.SUCCESS, DashboardTaskStatus.FAILURE]:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete task that is still processing"
        )
    
    db.delete(task)
    db.commit()
    
    return {"message": "Task deleted successfully"}

@router.post("/analyze-columns", response_model=UnifiedAnalysisResponse)
async def create_dashboard_from_columns(
    request: ColumnSelectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    1. User selects specific columns from tables.
    2. Fetch specific data.
    3. Create Dashboard based on optional query.
    """
    try:
        service = DashboardService(db)
        
        # Returns Dict[str, pd.DataFrame]
        data_map = await service.get_data_from_db_selection(selection=request.selection)
        
        if not data_map:
            raise HTTPException(status_code=400, detail="Selected columns returned no data.")

        dashboard_name = request.dashboard_name or "Specific Column Analysis"
        
        result = await service.create_generated_dashboard(
            user=current_user,
            df=data_map, # Passing dict here
            dashboard_name=dashboard_name,
            source_description="Custom Column Selection",
            user_requirements=request.query
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return JSONResponse(content={
            **result,
            "data_source_type": "database_columns",
            "message": "Dashboard created from selected columns."
        })

    except Exception as e:
        logger.error(f"Column analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/", response_model=DashboardListResponse)
async def get_dashboards(
    skip: int = 0,
    limit: int = 20,
    search: str = None,
    dashboard_type: str = Query(None, regex="^(standard|strategic|predictive|executive|operational|financial|marketing|all)$"),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user dashboards with enhanced filtering"""
    try:
        service = DashboardService(db)
        dashboards, total = service.get_dashboards(current_user, skip, limit, search)
        
        if dashboard_type and dashboard_type != "all":
            filtered_dashboards = []
            for dash in dashboards:
                dash_type = dash.data_filters.get("dashboard_type", "standard")
                if (dashboard_type == "strategic" and "strategic" in str(dash_type).lower()) or \
                   (dashboard_type == "predictive" and "predictive" in str(dash_type).lower()) or \
                   (dashboard_type == "executive" and dash_type == "executive") or \
                   (dashboard_type == "operational" and dash_type == "operational") or \
                   (dashboard_type == "financial" and dash_type == "financial") or \
                   (dashboard_type == "marketing" and dash_type == "marketing") or \
                   (dashboard_type == "standard" and dash_type == "standard"):
                    
                    if date_from and dash.created_at < date_from:
                        continue
                    if date_to and dash.created_at > date_to:
                        continue
                        
                    filtered_dashboards.append(dash)
            dashboards = filtered_dashboards
            total = len(filtered_dashboards)
        
        response_data = {
            "dashboards": [
                {
                    "id": dash.id,
                    "name": dash.name,
                    "description": dash.description,
                    "created_at": dash.created_at.isoformat(),
                    "updated_at": dash.updated_at.isoformat(),
                    "data_source": dash.data_filters.get('data_source', 'unknown'),
                    "dashboard_type": dash.data_filters.get('dashboard_type', 'standard'),
                    "analysis_depth": dash.data_filters.get('analysis_depth', 'standard'),
                    "last_refreshed_at": dash.last_refreshed_at.isoformat() if dash.last_refreshed_at else None
                }
                for dash in dashboards
            ],
            "pagination": {
                "skip": skip,
                "limit": limit,
                "total": total,
                "has_more": (skip + limit) < total
            }
        }
        
        return JSONResponse(content=response_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching dashboards: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/{dashboard_id}")
async def get_dashboard_by_id(
    dashboard_id: int,
    include_analysis: bool = Query(True),
    include_visualizations: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get dashboard by ID with optional details"""
    try:
        service = DashboardService(db)
        dashboard = service.get_dashboard_by_id(dashboard_id, current_user)
        
        if not dashboard:
            raise HTTPException(status_code=404, detail="Dashboard not found")
        
        response_data = {
            "id": dashboard.id,
            "name": dashboard.name,
            "description": dashboard.description,
            "layout_config": dashboard.layout_config,
            "data_filters": dashboard.data_filters,
            "created_at": dashboard.created_at.isoformat(),
            "updated_at": dashboard.updated_at.isoformat(),
            "last_refreshed_at": dashboard.last_refreshed_at.isoformat() if dashboard.last_refreshed_at else None,
            "metadata": {
                "dashboard_type": dashboard.data_filters.get("dashboard_type", "standard"),
                "analysis_depth": dashboard.data_filters.get("analysis_depth", "standard"),
                "data_source": dashboard.data_filters.get("data_source", "unknown")
            }
        }
        
        if include_analysis and dashboard.analysis_results:
            response_data["analysis_results"] = dashboard.analysis_results
        
            if isinstance(dashboard.analysis_results, dict):
                response_data["analysis_summary"] = {
                    "total_kpis": len(dashboard.analysis_results.get("enhanced_metrics", {}).get("kpis", [])),
                    "total_visualizations": len(dashboard.analysis_results.get("advanced_visualizations", {}).get("chart_recommendations", [])),
                    "data_quality_score": dashboard.analysis_results.get("comprehensive_data_quality", {}).get("overall_score", 0),
                    "strategic_insights": len(dashboard.analysis_results.get("strategic_business_insights", {}).get("key_insights", []))
                }
        
        if include_visualizations:
            components = service.get_dashboard_components(dashboard_id, current_user) or []
            response_data["components"] = [
                {
                    "id": comp.id,
                    "component_id": comp.id,
                    "component_type": comp.component_type,
                    "title": comp.title,
                    "data_source": comp.data_source,
                    "config": comp.visualization_config,
                    "visualization_config": comp.visualization_config,
                    "position": comp.position
                }
                for comp in components
            ]
        
        return JSONResponse(content=response_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching dashboard {dashboard_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/create")
async def create_dashboard(
    dashboard: DashboardCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new dashboard manually"""
    try:
        service = DashboardService(db)
        result = service.create_dashboard(dashboard, current_user)
        response_data = {
            "id": result.id,
            "name": result.name,
            "description": result.description,
            "created_at": result.created_at.isoformat()
        }
        return JSONResponse(content=response_data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.put("/{dashboard_id}")
async def update_dashboard(
    dashboard_id: int,
    dashboard: DashboardUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update dashboard"""
    try:
        service = DashboardService(db)
        result = service.update_dashboard(dashboard_id, dashboard, current_user)
        
        if not result:
            raise HTTPException(status_code=404, detail="Dashboard not found")
            
        response_data = {
            "id": result.id,
            "name": result.name,
            "description": result.description,
            "updated_at": result.updated_at.isoformat()
        }
        return JSONResponse(content=response_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating dashboard {dashboard_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/{dashboard_id}")
async def delete_dashboard(
    dashboard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete dashboard"""
    try:
        service = DashboardService(db)
        success = service.delete_dashboard(dashboard_id, current_user)
        
        if not success:
            raise HTTPException(status_code=404, detail="Dashboard not found")
            
        return JSONResponse(content={"message": "Dashboard deleted successfully"})
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting dashboard {dashboard_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

# --- Component-Level Endpoints ---

@router.get("/{dashboard_id}/components/{component_id}")
async def get_component(
    dashboard_id: int,
    component_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single dashboard component by ID"""
    service = DashboardService(db)
    component = service.management_service.get_component_by_id(component_id, current_user)

    if not component or component.dashboard_id != dashboard_id:
        raise HTTPException(status_code=404, detail="Component not found")

    return JSONResponse(content={
        "id": component.id,
        "dashboard_id": component.dashboard_id,
        "component_type": component.component_type,
        "title": component.title,
        "data_source": component.data_source,
        "visualization_config": component.visualization_config,
        "position": component.position,
        "created_at": component.created_at.isoformat(),
        "updated_at": component.updated_at.isoformat()
    })


@router.patch("/{dashboard_id}/components/positions")
async def batch_update_positions(
    dashboard_id: int,
    batch: BatchPositionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Batch position update for multiple components (drag-drop rearrange)"""
    service = DashboardService(db)

    success = service.management_service.batch_update_positions(
        dashboard_id, current_user, batch.updates
    )

    if not success:
        raise HTTPException(status_code=404, detail="Dashboard not found or update failed")

    return JSONResponse(content={
        "message": f"Updated positions for {len(batch.updates)} components",
        "dashboard_id": dashboard_id
    })


@router.patch("/{dashboard_id}/components/{component_id}")
async def edit_component_direct(
    dashboard_id: int,
    component_id: int,
    edit: ComponentDirectEdit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Direct property edit on a component (title, chart type, axes, colors, etc.)"""
    try:
        service = DashboardService(db)

        # Verify component belongs to this dashboard
        component = service.management_service.get_component_by_id(component_id, current_user)
        if not component or component.dashboard_id != dashboard_id:
            raise HTTPException(status_code=404, detail="Component not found")

        edit_data = edit.dict(exclude_unset=True)
        if not edit_data:
            raise HTTPException(status_code=400, detail="No fields provided for update")

        result = await service.edit_component_direct(component_id, current_user, edit_data)

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Component edit failed for {component_id}: {e}")
        raise HTTPException(status_code=500, detail="Component edit failed")


@router.post("/{dashboard_id}/components/{component_id}/edit-with-prompt")
async def edit_component_with_prompt(
    dashboard_id: int,
    component_id: int,
    edit: ComponentPromptEdit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """AI-driven chart edit via natural language instruction"""
    try:
        service = DashboardService(db)

        component = service.management_service.get_component_by_id(component_id, current_user)
        if not component or component.dashboard_id != dashboard_id:
            raise HTTPException(status_code=404, detail="Component not found")

        result = await service.edit_component_with_prompt(component_id, current_user, edit.instruction)

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prompt-based edit failed for component {component_id}: {e}")
        raise HTTPException(status_code=500, detail="Prompt-based edit failed")


@router.post("/{dashboard_id}/chat-edit")
async def chat_edit_dashboard(
    dashboard_id: int,
    body: DashboardChatMessage,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Dashboard-level chat edit: natural language instruction to edit/add/remove charts"""
    try:
        service = DashboardService(db)

        dashboard = service.get_dashboard_by_id(dashboard_id, current_user)
        if not dashboard:
            raise HTTPException(status_code=404, detail="Dashboard not found")

        result = await service.chat_edit_dashboard(dashboard_id, current_user, body.instruction)

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat edit failed for dashboard {dashboard_id}: {e}")
        raise HTTPException(status_code=500, detail="Chat edit failed")


@router.patch("/{dashboard_id}/components/{component_id}/position")
async def update_component_position(
    dashboard_id: int,
    component_id: int,
    position: ComponentPositionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lightweight position-only update for a component"""
    service = DashboardService(db)

    component = service.management_service.get_component_by_id(component_id, current_user)
    if not component or component.dashboard_id != dashboard_id:
        raise HTTPException(status_code=404, detail="Component not found")

    position_data = position.dict()
    updated = service.management_service.update_component_position(component_id, current_user, position_data)

    if not updated:
        raise HTTPException(status_code=500, detail="Failed to update position")

    return JSONResponse(content={
        "id": updated.id,
        "position": updated.position,
        "updated_at": updated.updated_at.isoformat()
    })


@router.put("/{dashboard_id}/layout")
async def save_dashboard_layout(
    dashboard_id: int,
    layout: SaveLayoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Save the full dashboard layout (component order + sizes) in one request"""
    service = DashboardService(db)

    items = [item.dict() for item in layout.components]
    success = service.management_service.save_layout(dashboard_id, current_user, items)

    if not success:
        raise HTTPException(status_code=404, detail="Dashboard not found or save failed")

    # Invalidate cache
    user_id = service._get_user_id(current_user)
    service._invalidate_dashboard_cache(dashboard_id, user_id)

    return JSONResponse(content={
        "message": "Layout saved successfully",
        "dashboard_id": dashboard_id,
        "components_updated": len(items)
    })


@router.delete("/{dashboard_id}/components/{component_id}")
async def delete_component(
    dashboard_id: int,
    component_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a single dashboard component"""
    service = DashboardService(db)

    component = service.management_service.get_component_by_id(component_id, current_user)
    if not component or component.dashboard_id != dashboard_id:
        raise HTTPException(status_code=404, detail="Component not found")

    success = service.management_service.delete_component(component_id, current_user)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete component")

    # Invalidate cache
    user_id = service._get_user_id(current_user)
    service._invalidate_dashboard_cache(dashboard_id, user_id)

    return JSONResponse(content={"message": "Component deleted successfully"})


@router.get("/{dashboard_id}/data-with-visualizations")
async def get_dashboard_data_with_visualizations(
    dashboard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get dashboard with generated visualizations data
    """
    try:
        service = DashboardService(db)
        result = await service.get_dashboard_data_with_visualizations(dashboard_id, current_user)
        
        return JSONResponse({
            "success": True,
            **result
        })
        
    except Exception as e:
        logger.error(f"Dashboard data with visualizations retrieval failed: {str(e)}")
        return JSONResponse({
            "error": f"Dashboard data retrieval failed: {str(e)}",
            "success": False
        }, status_code=500)

@router.post("/{dashboard_id}/refresh")
async def refresh_dashboard(
    dashboard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Re-execute stored SQL for all components to fetch latest data.
    KPI components get updated scalar values; chart components get regenerated visualizations.
    """
    try:
        service = DashboardService(db)
        result = await service.refresh_dashboard_data(dashboard_id, current_user)
        return JSONResponse(content=result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Dashboard refresh failed for {dashboard_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Dashboard refresh failed: {str(e)}")


@router.get("/{dashboard_id}/export/html-enhanced")
async def export_dashboard_html_enhanced(
    dashboard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Export dashboard as a standalone HTML file.
    Uses Tailwind CSS + Chart.js to match the specific "dashboard4.html" design.
    """
    try:
        # 1. Fetch Dashboard Data via Service
        dashboard_service = DashboardService(db)
        dashboard = dashboard_service.get_dashboard_by_id(dashboard_id, current_user)
        
        if not dashboard:
            raise HTTPException(status_code=404, detail="Dashboard not found")
        
        # 2. Convert SQLAlchemy Model to Dict (for JSON serialization)
        # This assumes your Dashboard model has a .to_dict() method or you can use Pydantic .dict()
        dashboard_data = {
            "dashboard_id": dashboard.id,
            "dashboard_name": dashboard.name,
            "created_at": dashboard.created_at,
            "analysis_results": dashboard.analysis_results, # The heavy JSON payload
            "layout_config": dashboard.layout_config
        }
        
        # 3. Generate HTML
        export_service = DashboardExportService()
        html_content = export_service.generate_html(dashboard_data)
        
        # 4. Return Response
        filename = f"dashboard_{dashboard_id}_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
        
        return HTMLResponse(
            content=html_content, 
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"HTML export failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")
    
@router.get("/discover/recommendations")
async def get_dashboard_recommendations(
    regenerate: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user)
):
    """
    Analyzes all non-empty database tables and suggests potential dashboards.
    Returns cached recommendations from DB if available.
    Pass regenerate=true to generate fresh, different recommendations.
    """
    ignore_tables = [
        'data_sources',
        'data_transformations',
        'schema_mappings_db',
        'pdpl_compliance_logs',
        'data_masking_logs',
        'threat_intelligence',
        'transactions',
        'security_incidents',
        'compliance_controls',
        'audit_logs',
        'penetration_tests',
        'vulnerabilities',
        'encryption_keys',
        'third_party_risks',
        'security_policies',
        'behavioral_anomalies',
        'dashboard_shares',
        'zero_trust_rules',
        'threat_intelligence_feeds',
        'security_trainings',
        'data_classification_logs',
        'document_analyses',
        'financial_terminology',
        'scenario_analyses',
        'bias_tests',
        'model_audits',
        'ethics_compliance',
        'formula_definitions',
        'user_preferences',
        'users',
        'data_ingestion_logs',
        'data_consents',
        'data_retention',
        'security_events',
        'access_logs',
        'conversation_sessions',
        'nlp_query_logs',
        'forecast_models',
        'predictions',
        'model_performances',
        'dashboards',
        'dashboard_components',
        'dashboard_snapshots',
        'dashboard_exports',
        'dashboard_recommendations',
        'kpis',
        'alert_rules',
        'suppliers',
        'employees',
        'gl_entries',
        'trial_balances',
        'trial_balance_snapshots',
        'gl_accounts',
        'journal_batches',
        'journal_headers',
        'budget_versions',
        'unified_financial_records',
        'risk_assessments',
        'sales_orders',
        'purchase_orders',
        'ap_invoices',
        'purchase_registers',
        'inventory_items',
        'journal_lines',
        'fixed_assets',
        'expenses',
        'travel_expenses',
        'human_resources_costs',
        'budget_lines',
        'kpi_annotations',
        'sales_order_lines',
        'purchase_order_lines',
        'ap_invoice_lines',
        'accounts_payable',
        'purchase_order_invoice_links',
        'ap_payment_allocations',
        'goods_receipt_notes',
        'travel_expense_lines',
        'standard_cost_variances',
        'kpi_annotation_history',
        'sales_order_invoice_links',
        'goods_receipt_lines',
        'invoice_lines',
        'inventory_movements',
        'accrual_entries',
        'accrual_lines',
        'dashboard_notifications',
        'data_change_events',
    ]
    service = DashboardService(db)

    # When regenerating, load current cached recommendations to pass as context
    previous_recommendations = None
    if regenerate:
        previous_recommendations = service.get_cached_recommendations(current_user.id)

    recommendations = await service.generate_system_dashboard_recommendations(
        user=current_user,
        ignore_list=ignore_tables,
        regenerate=regenerate,
        previous_recommendations=previous_recommendations,
    )
    return {"status": "success", "recommendations": recommendations}