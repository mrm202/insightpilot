// lib/types/core-data.ts
export interface DataIngestionLog {
  id: number
  log_id: number
  status: string
  file_name: string
  rows_processed: number
  rows_inserted: number
  quality_score?: number
  started_at: string
  completed_at?: string
  error_message?: string
  source_type?: string
  timestamp?: string
  records_processed?: number
}

export interface DataSource {
  id: number
  name: string
  source_type: string
  is_active: boolean
  last_sync?: string
  sync_frequency: string
  created_by?: string
  connection_string?: string
  api_endpoint?: string
  api_key?: string
  schema_mapping?: any
}

export interface IngestionResultOld {
  log_id: number
  rows_processed: number
  rows_inserted: number
  quality_report: any
  anomalies: any[]
  schema_mappings: any[]
}

export interface DataQualityMetric {
  period_days: number
  overall_quality_score: number
  completeness_score: number
  accuracy_score: number
  consistency_score: number
  anomaly_count?: number
  total_rows_processed?: number
  success_rate?: number
  recommendations?: string[]
}

export interface EntityCounts {
  customers: number
  invoices: number
  inventory_items: number
  suppliers: number
  data_sources: number
}

export interface SchemaMappingTemplate {
  name: string
  description: string
  entities: string[]
}

export interface UnifiedDataResponse {
  data: any[]
  total_records: number
  filters_applied: any
  columns: string[]
  generated_at: string
}

export interface IngestionLogsResponse {
  logs: DataIngestionLog[]
  total: number
  skip: number
  limit: number
}

export interface FileItem {
    id: string;
    file: File;
    name: string;
    size: number;
    type: string;
    status: 'pending' | 'uploading' | 'processing' | 'completed' | 'error';
    progress: number;
    currentStep?: string;
    taskId?: string;
    error?: string;
    rowsProcessed?: number;
    rowsSucceeded?: number;
    rowsFailed?: number;
}

export enum TaskStatus {
  PENDING = "pending",
  QUEUED = "queued",
  PROCESSING = "processing",
  COMPLETED = "completed",
  FAILED = "failed",
  CANCELLED = "cancelled",
  RETRYING = "retrying"
}

export interface IngestionResult {
  id: number;
  task_id: string;
  celery_task_id: string | null;
  file_name: string;
  file_url: string | null;
  file_size_bytes: number | null;
  source_type: string;
  source_system: string | null;
  business_unit: string | null;
  status: TaskStatus;
  progress_percentage: number;
  current_step: string | null;
  created_at: string;
  queued_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number;
  rows_processed: number;
  rows_succeeded: number;
  rows_failed: number;
  error_message: string | null;
  retry_count: number;
  max_retries: number;
  user_id: number;
  ingestion_log_id: number | null;
  metadata: Record<string, any> | null;
  result_summary: Record<string, any> | null;
  is_terminal_state: boolean;
  can_retry: boolean;
}

export interface IngestionTaskResponse {
  id: number;
  task_id: string;
  celery_task_id?: string;
  file_name: string;
  file_url?: string;
  file_size_bytes?: number;
  source_type: string;
  source_system?: string;
  business_unit?: string;
  status: 'pending' | 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled' | 'retrying';
  progress_percentage: number;
  current_step?: string;
  created_at: string;
  queued_at?: string;
  started_at?: string;
  completed_at?: string;
  duration_seconds: number;
  rows_processed: number;
  rows_succeeded: number;
  rows_failed: number;
  error_message?: string;
  retry_count: number;
  max_retries: number;
  user_id: number;
  ingestion_log_id?: number;
  metadata?: Record<string, any>;
  result_summary?: Record<string, any>;
  is_terminal_state: boolean;
  can_retry: boolean;
}

export interface TaskStatusUpdate {
  task_id: string;
  status: TaskStatus;
  progress_percentage: number;
  current_step: string | null;
  rows_processed: number;
  is_complete: boolean;
}