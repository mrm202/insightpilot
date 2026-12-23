# core_data_transformation/schemas.py
from pydantic import BaseModel, BeforeValidator, Field
from typing import Optional, Dict, Any, List, Union, Annotated
from datetime import datetime
from enum import Enum

class DataSourceType(str, Enum):
    EXCEL = "excel"
    CSV = "csv"
    JSON = "json"
    DATABASE = "database"
    API = "api"
    CUSTOM = "custom"
    PARQUET = "parquet"

class IngestionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"

# Pydantic V2 compatibility validator
def validate_entity_type(v: Any) -> str:
    if isinstance(v, str):
        return v
    if hasattr(v, 'value'):
        return v.value
    return str(v)

EntityType = Annotated[str, BeforeValidator(validate_entity_type)]

class FieldMapping(BaseModel):
    source_column: str
    target_field: str
    transformation_type: Optional[str] = None
    transformation_params: Dict[str, Any] = {}
    confidence: float = 0.0

class ForeignKeyRelation(BaseModel):
    """Defines a relationship detected by AI"""
    source_column: Optional[str] = None  # The column in the source file
    target_entity: str                 # The abstract entity name (e.g. "Customer")
    target_table: Optional[str] = None # The specific DB table (e.g. "customers")
    lookup_field: str = "id_external"  # The field to match against

class SchemaMapping(BaseModel):
    entity: EntityType
    confidence: float
    is_primary: bool = False
    field_mappings: Dict[str, str]
    transformation_rules: List[Dict[str, Any]] = []
    validation_rules: List[Dict[str, Any]] = []
    entity_properties: Dict[str, Any] = {}
    primary_key_candidate: Optional[str] = None
    
    # Enhanced relationship tracking
    foreign_key_relations: List[ForeignKeyRelation] = [] 
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class DataUploadRequest(BaseModel):
    file_name: str
    file_content: bytes
    source_type: DataSourceType
    source_system: str
    business_unit: Optional[str] = "Default"
    metadata: Dict[str, Any] = {}
    user_entity_hint: Optional[str] = None
    user_id: Optional[int] = None

class ColumnAnalysis(BaseModel):
    column_name: str
    data_type: str
    null_percentage: float
    unique_values: int
    sample_values: List[Any] = []
    pattern_detected: Optional[str] = None
    business_semantic: Optional[str] = None

class QualityReport(BaseModel):
    completeness_score: float
    consistency_score: float
    accuracy_score: float
    success_rate: float
    overall_score: float
    total_rows_processed: int
    rows_inserted: int
    anomaly_count: int
    anomalies: List[Dict[str, Any]] = []
    data_quality_grade: str
    recommendations: List[str] = []

class IngestionResult(BaseModel):
    log_id: int
    rows_processed: int
    rows_inserted: int
    quality_report: Union[QualityReport, Dict[str, Any]]
    anomalies: List[str] = []
    schema_mappings: List[SchemaMapping]
    ai_insights: Dict[str, Any] = {}
    created_tables: List[str] = []
    warnings: List[str] = []
    file_name: Optional[str] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# --- MULTI-FILE PROCESSING ---

class FileProcessingOrder(BaseModel):
    file_name: str
    rank: int
    entity_type: Optional[str] = None
    reasoning: Optional[str] = None

class FilePrioritizationResult(BaseModel):
    processing_order: List[FileProcessingOrder]
    dependency_graph: Dict[str, List[str]] = {}
    circular_dependencies_detected: bool = False

class MultiFileIngestionResult(BaseModel):
    total_files: int
    successful_files: int
    failed_files: int
    prioritization_plan: Optional[FilePrioritizationResult] = None
    results: List[IngestionResult] = []
    overall_summary: Dict[str, Any] = {}

# ---------------------------------------------

class DataIngestionStatus(BaseModel):
    log_id: int
    status: IngestionStatus
    file_name: str
    rows_processed: int
    rows_inserted: int
    quality_score: Optional[float]
    started_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]

class DataSourceCreate(BaseModel):
    name: str
    source_type: str
    connection_string: Optional[str] = None
    api_endpoint: Optional[str] = None
    api_key: Optional[str] = None
    schema_mapping: Optional[Dict[str, Any]] = None
    sync_frequency: str = "daily"

class DataSourceResponse(BaseModel):
    id: int
    name: str
    source_type: str
    is_active: bool
    last_sync: Optional[datetime]
    sync_frequency: str

    class Config:
        from_attributes = True

class DataTransformationCreate(BaseModel):
    name: str
    description: str
    source_query: str
    transformation_rules: Dict[str, Any]
    target_schema: Dict[str, Any]

class ERPConnectionConfig(BaseModel):
    system_type: str 
    base_url: str
    client_id: str
    client_secret: str
    company_code: str
    language: str = "EN"

class APIIngestionRequest(BaseModel):
    connection_config: ERPConnectionConfig
    endpoint: str
    parameters: Dict[str, Any]
    data_mapping: Dict[str, Any]

class DataQualityMetric(BaseModel):
    rule_name: str
    rule_type: str
    passed_count: int
    failed_count: int
    success_rate: float
    last_checked: datetime

class SchemaEvolutionLog(BaseModel):
    id: int
    change_type: str
    entity_name: str
    change_details: Dict[str, Any]
    applied_at: datetime
    applied_by: str

class WorkflowSummary(BaseModel):
    file_name: str
    header_row: int
    columns_detected: int
    entities_mapped: int
    records_ingested: int
    unified_data_shape: tuple
    data_quality_score: Optional[float]
    ai_insights: Optional[Dict[str, Any]] = None

class TransformationResult(BaseModel):
    original_dataframe: Dict[str, Any]
    transformed_dataframe: Dict[str, Any]
    mappings: List[SchemaMapping]
    analysis: Dict[str, Any]
    transformation_strategy: Dict[str, Any]
    schema_evolution_analysis: Dict[str, Any]
    transformation_summary: Dict[str, Any]

class UnifiedFinancialRecord(BaseModel):
    id: Optional[int] = None
    source_system: str
    transaction_date: Optional[datetime] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    description: Optional[str] = None
    entity_type: EntityType
    entity_id: str
    created_at: Optional[datetime] = None
    additional_data: Dict[str, Any] = {}
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class EntityDetectionResult(BaseModel):
    """Result of AI entity detection"""
    top_3_entity_suggestions: List[str]
    primary_entity_recommendation: str
    confidence_score: float
    reasoning: str
    entity_identification: List[str]
    entity_properties: Dict[str, Any] = {}
    schema_hints: Dict[str, Any] = {}

class DynamicEntitySchema(BaseModel):
    entity_name: str
    fields: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]] = []
    constraints: List[Dict[str, Any]] = []
    indices: List[Dict[str, Any]] = []
    ai_generated: bool = True
    confidence: float = 0.0

class GenericEntity(BaseModel):
    id: Optional[int] = None
    ingestion_log_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    entity_type: EntityType
    entity_data: Dict[str, Any] = {}
    metadata: Dict[str, Any] = {}
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class IngestionTaskStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"

class IngestionTaskResponse(BaseModel):
    id: int
    task_id: str
    celery_task_id: Optional[str] = None
    file_name: str
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = None
    source_type: str
    source_system: Optional[str] = None
    business_unit: Optional[str] = None
    status: IngestionTaskStatus
    progress_percentage: float = 0.0
    current_step: Optional[str] = None
    created_at: datetime
    queued_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0
    rows_processed: int = 0
    rows_succeeded: int = 0
    rows_failed: int = 0
    error_message: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    user_id: int
    ingestion_log_id: Optional[int] = None
    task_metadata: Optional[Dict[str, Any]] = None
    result_summary: Optional[Dict[str, Any]] = None
    is_terminal_state: bool
    can_retry: bool
    
    class Config:
        from_attributes = True

class IngestionTaskCreate(BaseModel):
    file_name: str
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = None
    source_type: str
    source_system: Optional[str] = None
    business_unit: Optional[str] = None
    user_id: int
    metadata: Optional[Dict[str, Any]] = None
    max_retries: int = Field(default=3, ge=0, le=10)

class IngestionTaskUpdate(BaseModel):
    status: Optional[IngestionTaskStatus] = None
    progress_percentage: Optional[float] = Field(None, ge=0.0, le=100.0)
    current_step: Optional[str] = None
    rows_processed: Optional[int] = None
    rows_succeeded: Optional[int] = None
    rows_failed: Optional[int] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    result_summary: Optional[Dict[str, Any]] = None