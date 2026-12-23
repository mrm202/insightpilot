from pydantic import BaseModel, validator, Field, HttpUrl
from typing import Optional, Dict, Any, List, Union
from datetime import datetime
from enum import Enum

# --- Enums ---
class DashboardLayout(str, Enum):
    GRID = "grid"
    FLEX = "flex"
    FREE = "free"

class ComponentType(str, Enum):
    LINE_CHART = "line"
    BAR_CHART = "bar"
    PIE_CHART = "pie"
    KPI = "kpi"
    DATA_TABLE = "data_table"
    PIVOT_TABLE = "pivot_table"
    SCATTER_CHART = "scatter"
    HEATMAP = "heatmap"
    AREA_CHART = "area"

class AnalysisDepth(str, Enum):
    BASIC = "basic"
    STANDARD = "standard"
    COMPREHENSIVE = "comprehensive"
    DEEP = "deep"

class DashboardType(str, Enum):
    STANDARD = "standard"
    EXECUTIVE = "executive"
    OPERATIONAL = "operational"
    FINANCIAL = "financial"
    MARKETING = "marketing"
    PREDICTIVE = "predictive"
    STRATEGIC = "strategic_analysis"

# --- Dashboard Core Schemas ---
class DashboardCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    layout_config: Dict[str, Any]
    data_filters: Optional[Dict[str, Any]] = None
    is_public: bool = False

    @validator('name')
    def name_not_empty(cls, v):
        if not v.strip():
            raise ValueError('Dashboard name cannot be empty')
        return v.strip()

class DashboardUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    layout_config: Optional[Dict[str, Any]] = None
    data_filters: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None

class DashboardResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    layout_config: Dict[str, Any]
    data_filters: Optional[Dict[str, Any]]
    analysis_results: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = False
    created_by: str
    created_at: datetime
    updated_at: datetime
    last_refreshed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class SqlQueryRequest(BaseModel):
    query: str = Field(..., description="Raw SQL query to execute for testing purposes")

class TableSelectionRequest(BaseModel):
    table_names: List[str] = Field(..., min_items=1, description="List of table names from the database to analyze")
    dashboard_name: Optional[str] = Field(None, description="Custom name for the generated dashboard")
    sample_size: Optional[int] = Field(50000, ge=1, le=100000, description="Number of rows to sample")
    query: Optional[str] = Field(None, description="User expectation e.g., 'Predictive Dashboard', 'Expense Analysis'")

    @validator('table_names')
    def table_names_valid(cls, v):
        for table in v:
            if any(char in table for char in [';', '--', '/*', '*/', 'xp_']):
                raise ValueError(f'Invalid table name: {table}')
        return v

class ColumnSelectionRequest(BaseModel):
    selection: Dict[str, List[str]] = Field(
        ..., 
        description="Dictionary mapping table names to lists of specific columns to analyze"
    )
    dashboard_name: Optional[str] = Field(None, description="Custom name for the generated dashboard")
    query: Optional[str] = Field(None, description="User expectation e.g., 'Predictive Dashboard', 'Expense Analysis'")

    @validator('selection')
    def selection_valid(cls, v):
        for table, columns in v.items():
            if any(char in table for char in [';', '--', '/*', '*/', 'xp_']):
                raise ValueError(f'Invalid table name: {table}')
            if columns:
                for col in columns:
                    if any(char in col for char in [';', '--', '/*', '*/']):
                        raise ValueError(f'Invalid column name: {col}')
        return v

class UnifiedAnalysisResponse(BaseModel):
    dashboard_id: int
    dashboard_name: str
    analysis_results: Dict[str, Any]
    data_source_type: str
    created_at: str
    message: str

class DashboardListResponse(BaseModel):
    dashboards: List[DashboardResponse]
    pagination: Dict[str, Any]

class PaginatedResponse(BaseModel):
    dashboards: List[DashboardResponse]
    pagination: Dict[str, Any]
    metadata: Dict[str, Any]

# --- Component Schemas ---
class DashboardComponentCreate(BaseModel):
    dashboard_id: int
    component_type: str
    title: str = Field(..., min_length=1, max_length=255)
    data_source: Dict[str, Any]
    visualization_config: Dict[str, Any]
    position: Dict[str, Any]

class ComponentPositionUpdate(BaseModel):
    x: int = Field(..., ge=0)
    y: int = Field(..., ge=0)
    w: int = Field(..., ge=1, le=12)
    h: int = Field(..., ge=1, le=12)

class ComponentResponse(BaseModel):
    id: int
    dashboard_id: int
    component_type: str
    title: str
    data_source: Dict[str, Any]
    visualization_config: Dict[str, Any]
    position: Dict[str, Any]
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class DashboardDataResponse(BaseModel):
    dashboard: Dict[str, Any]
    components: List[Dict[str, Any]]
    augmented_insights: Optional[Dict[str, Any]]
    metadata: Dict[str, Any]

# --- Filter Schemas ---
class DashboardFilter(BaseModel):
    search: Optional[str] = None
    dashboard_type: Optional[DashboardType] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    created_by: Optional[str] = None
    tags: Optional[List[str]] = None

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class DashboardTaskStatusEnum(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"

class DashboardTaskResponse(BaseModel):
    id: str
    user_id: int
    dashboard_id: Optional[int] = None
    status: DashboardTaskStatusEnum
    progress: int = Field(ge=0, le=100)
    current_step: Optional[str] = None
    total_steps: int = 4
    
    # Input parameters
    table_names: List[str]
    query: Optional[str] = None
    dashboard_name: Optional[str] = None
    sample_size: int
    
    # Results
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    # Timestamps
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Computed fields
    duration_seconds: Optional[int] = None
    
    class Config:
        from_attributes = True
    
    @classmethod
    def model_validate(cls, obj):
        """Custom validation to compute duration"""
        data = super().model_validate(obj)
        
        if obj.started_at and obj.completed_at:
            duration = (obj.completed_at - obj.started_at).total_seconds()
            data.duration_seconds = int(duration)
        
        return data

class DashboardTaskListResponse(BaseModel):
    tasks: List[DashboardTaskResponse]
    total: int
    page: int
    page_size: int


# --- Component Edit Schemas ---
class ComponentDirectEdit(BaseModel):
    """Schema for direct property edits on a dashboard component"""
    # Config-only fields (no data re-fetch needed)
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    colors: Optional[List[str]] = None
    show_legend: Optional[bool] = None
    show_data_labels: Optional[bool] = None
    orientation: Optional[str] = Field(None, pattern="^(v|h)$")
    # Structural fields (trigger data re-fetch and Plotly rebuild)
    component_type: Optional[str] = None
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    aggregation: Optional[str] = Field(None, pattern="^(sum|mean|count|min|max|median)$")
    sort_by: Optional[str] = None
    sort_order: Optional[str] = Field(None, pattern="^(asc|desc)$")
    limit: Optional[int] = Field(None, ge=1, le=10000)
    filter_sql: Optional[str] = None

    @validator('filter_sql')
    def validate_filter_sql(cls, v):
        if v is None:
            return v
        blocked = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'TRUNCATE', '--', '/*', 'xp_']
        upper = v.upper()
        for keyword in blocked:
            if keyword in upper:
                raise ValueError(f'SQL filter contains blocked keyword: {keyword}')
        return v


class ComponentPromptEdit(BaseModel):
    """Schema for AI-driven chart editing via natural language"""
    instruction: str = Field(..., min_length=1, max_length=1000)


class BatchPositionUpdate(BaseModel):
    """Schema for batch position updates (drag-drop rearrange)"""
    updates: List[Dict[str, Any]] = Field(
        ...,
        min_items=1,
        description="List of {component_id: int, position: {x, y, w, h}}"
    )


class ComponentLayoutItem(BaseModel):
    """Single component's layout within a save-layout request"""
    component_id: int
    order: int = Field(..., ge=0)
    layout_size: str = Field("sm", pattern="^(sm|md-w|md-h|lg)$")


class SaveLayoutRequest(BaseModel):
    """Schema for saving the full dashboard layout (order + sizes for all components)"""
    components: List[ComponentLayoutItem] = Field(..., min_items=1)


class DashboardChatMessage(BaseModel):
    """Schema for dashboard-level chat edit instructions"""
    instruction: str = Field(..., min_length=1, max_length=2000)


class DashboardRecommendationResponse(BaseModel):
    recommendation: str
    description: Optional[str] = None
    tables: List[str] = []
    kpis: Optional[List[str]] = []
    complexity: Optional[str] = None
    business_value: Optional[str] = None

    class Config:
        from_attributes = True