import { apiClient, uploadClient } from './client'
import {
	DataIngestionLog,
	DataSource,
	IngestionResultOld,
	IngestionResult,
	IngestionTaskResponse,
	TaskStatus,
	DataQualityMetric,
	EntityCounts,
	SchemaMappingTemplate,
	UnifiedDataResponse,
	IngestionLogsResponse
} from '@/lib/types/core-data'

export const coreDataAPI = {

	async uploadFile(file: File, sourceSystem?: string, businessUnit?: string): Promise<IngestionResultOld> {
		const formData = new FormData()
		formData.append('file', file)
		if (sourceSystem) formData.append('source_system', sourceSystem)
		if (businessUnit) formData.append('business_unit', businessUnit)

		const response = await uploadClient.post('/core-data/ingest/file', formData)
		return response.data
	},

	async ingestUploadedFile(fileURL: string, sourceSystem?: string, businessUnit?: string): Promise<IngestionTaskResponse> {
		const params = new URLSearchParams();
		params.append('file_url', fileURL);
		if (sourceSystem) params.append('source_system', sourceSystem);
		if (businessUnit) params.append('business_unit', businessUnit);

		const response = await apiClient.post<IngestionTaskResponse>(`/core-data/ingest/file-upload?${params.toString()}`);

		const task = response.data;
		// console.log('Task queued:', task.task_id);
		return task;
	},

	async getTaskStatus(taskId: string): Promise<IngestionTaskResponse> {
		const response = await apiClient.get<IngestionTaskResponse>(
			`/core-data/ingest/tasks/${taskId}`
		);
		return response.data;
	},

	// Poll task status until completion
	async pollTaskStatus(
		taskId: string,
		onProgress?: (task: IngestionTaskResponse) => void,
		pollInterval: number = 5000,
		maxAttempts: number = 60 // 5 minutes with 5s interval
	): Promise<IngestionTaskResponse> {
		return new Promise((resolve, reject) => {
			let attempts = 0;

			const interval = setInterval(async () => {
				try {
					attempts++;

					// Check for timeout
					if (attempts > maxAttempts) {
						clearInterval(interval);
						reject(new Error('Task polling timeout - task took too long to complete'));
						return;
					}

					const task = await this.getTaskStatus(taskId);

					// Call progress callback if provided
					if (onProgress) {
						onProgress(task);
					}

					// Check if task is in terminal state
					if (task.is_terminal_state) {
						clearInterval(interval);

						if (task.status === 'completed') {
							resolve(task);
						} else if (task.status === 'failed') {
							reject(new Error(task.error_message || 'Task failed'));
						} else if (task.status === 'cancelled') {
							reject(new Error('Task was cancelled'));
						} else {
							reject(new Error(`Task ended in unexpected state: ${task.status}`));
						}
					}
				} catch (error) {
					clearInterval(interval);
					reject(error);
				}
			}, pollInterval);
		});
	},

	async getUserTasks(limit: number = 50, status?: TaskStatus): Promise<IngestionTaskResponse[]> {
		const params = new URLSearchParams();
		params.append('limit', limit.toString());
		if (status) params.append('status', status);

		const response = await apiClient.get<IngestionTaskResponse[]>(
			`/core-data/ingest/tasks?${params.toString()}`
		);
		return response.data;
	},

	async cancelTask(taskId: string): Promise<IngestionTaskResponse> {
		const response = await apiClient.post<IngestionTaskResponse>(
			`/core-data/ingest/tasks/${taskId}/cancel`
		);
		return response.data;
	},

	async retryTask(taskId: string): Promise<IngestionTaskResponse> {
		const response = await apiClient.post(`/core-data/ingest/tasks/${taskId}/retry`);
		return response.data;
	},

	async getIngestionLogs(skip: number = 0, limit: number = 20, status?: string): Promise<IngestionLogsResponse> {
		const params: any = {
			skip: skip.toString(),
			limit: limit.toString()
		}
		if (status && status !== 'all') params.status = status

		const response = await apiClient.get('/core-data/ingestion/logs', { params })
		return response.data
	},

	async getIngestionStatus(logId: number): Promise<DataIngestionLog> {
		const response = await apiClient.get(`/core-data/ingestion/status/${logId}`)
		return response.data
	},

	async getDataSources(skip: number = 0, limit: number = 100): Promise<DataSource[]> {
		const response = await apiClient.get('/core-data/data-sources', {
			params: { skip, limit }
		})
		return response.data
	},

	async createDataSource(dataSource: any): Promise<DataSource> {
		const response = await apiClient.post('/core-data/data-sources', dataSource)
		return response.data
	},

	async synchronizeDataSource(sourceId: number): Promise<any> {
		const response = await apiClient.post(`/core-data/synchronize/${sourceId}`)
		return response.data
	},

	async getDataQualityMetrics(days: number = 30): Promise<DataQualityMetric> {
		const response = await apiClient.get('/core-data/data-quality/metrics', {
			params: { days }
		})
		return response.data
	},

	async getDataQualityOverview(): Promise<any> {
		const response = await apiClient.get('/core-data/data-quality/overview')
		return response.data
	},

	async getEntityCounts(): Promise<EntityCounts> {
		const response = await apiClient.get('/core-data/entities/counts')
		return response.data
	},

	async getSchemaMappingTemplates(): Promise<{ templates: SchemaMappingTemplate[] }> {
		const response = await apiClient.get('/core-data/schema/mapping-templates')
		return response.data
	},

	async getSchemaEvolution(): Promise<any> {
		const response = await apiClient.get('/core-data/schema-evolution')
		return response.data
	},

	async getUnifiedData(filters?: {
		start_date?: string;
		end_date?: string;
		entity_type?: string;
		source_system?: string;
	}): Promise<UnifiedDataResponse> {
		const params: any = {}
		if (filters?.start_date) params.start_date = filters.start_date
		if (filters?.end_date) params.end_date = filters.end_date
		if (filters?.entity_type) params.entity_type = filters.entity_type
		if (filters?.source_system) params.source_system = filters.source_system

		const response = await apiClient.get('/core-data/unified-data', { params })
		return response.data
	},

	// New API methods for the additional features
	async getAllTablesData(limit_per_table: number = 5): Promise<any> {
		const response = await apiClient.get('/core-data/all-tables-data', {
			params: { limit_per_table }
		})
		return response.data
	},

	async getUnifiedDataPaginated(
		page: number = 1,
		page_size: number = 10,
		filters?: {
			start_date?: string;
			end_date?: string;
			entity_type?: string;
			source_system?: string;
		}
	): Promise<any> {
		const params: any = { page, page_size }
		if (filters?.start_date) params.start_date = filters.start_date
		if (filters?.end_date) params.end_date = filters.end_date
		if (filters?.entity_type) params.entity_type = filters.entity_type
		if (filters?.source_system) params.source_system = filters.source_system

		const response = await apiClient.get('/core-data/unified-data/paginated', { params })
		return response.data
	},

	async getIngestionChangesReport(logId: number): Promise<any> {
		const response = await apiClient.get(`/core-data/ingestion/${logId}/changes`)
		return response.data
	},

	async getSchemaEvolutionReport(): Promise<any> {
		const response = await apiClient.get('/core-data/schema-evolution/report')
		return response.data
	},

	// Additional methods for data quality and transformations
	async getDataQualityRules(): Promise<any[]> {
		try {
			const response = await apiClient.get('/core-data/data-quality/rules')
			return response.data
		} catch (error) {
			console.warn('Data quality rules endpoint not implemented yet')
			return []
		}
	},

	async getDataQualityResults(days: number = 7): Promise<any[]> {
		try {
			const response = await apiClient.get('/core-data/data-quality/results', {
				params: { days }
			})
			return response.data
		} catch (error) {
			console.warn('Data quality results endpoint not implemented yet')
			return []
		}
	},

	async executeDataQualityCheck(): Promise<any> {
		try {
			const response = await apiClient.post('/core-data/data-quality/execute')
			return response.data
		} catch (error) {
			console.warn('Data quality execute endpoint not implemented yet')
			return { message: 'Quality check execution not implemented' }
		}
	},

	async getDataTransformations(): Promise<any[]> {
		try {
			const response = await apiClient.get('/core-data/transformations')
			return response.data
		} catch (error) {
			console.warn('Data transformations endpoint not implemented yet')
			return []
		}
	},

	async executeDataTransformation(transformationId: number): Promise<any> {
		try {
			const response = await apiClient.post(`/core-data/transformations/${transformationId}/execute`)
			return response.data
		} catch (error) {
			console.warn('Data transformation execute endpoint not implemented yet')
			return { message: 'Transformation execution not implemented' }
		}
	},

	async getTransformationLogs(): Promise<any[]> {
		try {
			const response = await apiClient.get('/core-data/transformations/logs')
			return response.data
		} catch (error) {
			console.warn('Transformation logs endpoint not implemented yet')
			return []
		}
	},

	// Schema mapping templates API
	async getSchemaMappingTemplatesList(): Promise<{ templates: SchemaMappingTemplate[] }> {
		const response = await apiClient.get('/core-data/schema/mapping-templates')
		return response.data
	},

	// API ingestion methods
	async ingestFromAPI(request: any): Promise<any> {
		try {
			const response = await apiClient.post('/core-data/ingest/api', request)
			return response.data
		} catch (error) {
			console.warn('API ingestion endpoint not implemented yet')
			return { message: 'API ingestion not implemented' }
		}
	},

	// Schema evolution with detailed report
	async getDetailedSchemaEvolution(): Promise<any> {
		try {
			const response = await apiClient.get('/core-data/schema-evolution/report')
			return response.data
		} catch (error) {
			// Fallback to basic schema evolution
			return this.getSchemaEvolution()
		}
	},

	// Data source synchronization status
	async getDataSourceSyncStatus(sourceId: number): Promise<any> {
		try {
			const response = await apiClient.get(`/core-data/data-sources/${sourceId}/sync-status`)
			return response.data
		} catch (error) {
			console.warn('Data source sync status endpoint not implemented yet')
			return { status: 'unknown', last_sync: null }
		}
	},

	// Unified data with advanced filtering
	async getAdvancedUnifiedData(filters: {
		start_date?: string;
		end_date?: string;
		entity_type?: string;
		source_system?: string;
		business_unit?: string;
		status?: string;
	}): Promise<any> {
		const params: any = { ...filters }
		const response = await apiClient.get('/core-data/unified-data', { params })
		return response.data
	},

	// Data quality metrics with custom period
	async getCustomDataQualityMetrics(period_days: number = 30): Promise<DataQualityMetric> {
		const response = await apiClient.get('/core-data/data-quality/metrics', {
			params: { days: period_days }
		})
		return response.data
	},

	// Ingestion logs with advanced filtering
	async getAdvancedIngestionLogs(filters: {
		skip?: number;
		limit?: number;
		status?: string;
		source_type?: string;
		start_date?: string;
		end_date?: string;
	}): Promise<IngestionLogsResponse> {
		const params: any = { ...filters }
		const response = await apiClient.get('/core-data/ingestion/logs', { params })
		return response.data
	}
}