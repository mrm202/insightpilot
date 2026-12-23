// src/lib/api/dashboards.ts
import { apiClient, uploadClient } from './client'

export interface DashboardCreate {
  name: string
  description?: string
  layout_config: Record<string, any>
  data_filters?: Record<string, any>
  is_public: boolean
}

export interface DashboardCreateFromTables {
  dashboard_name: string
  table_names: string[],
  query: string,
}

export interface DashboardTaskResponse {
  id: string;
  user_id: number;
  dashboard_id: number | null;
  status: 'PENDING' | 'PROCESSING' | 'SUCCESS' | 'FAILURE';
  progress: number;
  current_step: string | null;
  total_steps: number;
  table_names: string[];
  query: string | null;
  dashboard_name: string | null;
  sample_size: number;
  result: any | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

export interface DashboardComponentCreate {
  dashboard_id: number
  component_type: string
  title: string
  data_source: Record<string, any>
  visualization_config: Record<string, any>
  position: Record<string, any>
}

export interface DashboardResponse {
  id: number
  name: string
  description?: string
  layout_config: Record<string, any>
  data_filters?: Record<string, any>
  is_public: boolean
  created_by: string
  created_at: string
  updated_at: string
  analysis_results?: Record<string, any>
  data_source?: string
  components?: ComponentResponse[]
}

export interface DashboardResponseFromTableAnalysis {
  dashboard_id: number
  dashboard_name: string
  analysis_results: Record<string, any>
  data_source_type?: string
  message?: string
  created_at: string
}

export interface ComponentResponse {
  id: number
  dashboard_id: number
  component_type: string
  title: string
  data_source: Record<string, any>
  visualization_config: Record<string, any>
  position: Record<string, any>
  config_updated?: boolean
  created_by: string
  created_at: string
  updated_at: string
}

export interface PaginatedResponse {
  dashboards: DashboardResponse[]
  pagination: {
    skip: number
    limit: number
    total: number
    has_more: boolean
  }
  metadata: Record<string, any>
}

export interface DataAnalysisRequest {
  data_source_type: 'sql_query' | 'dataframe' | 'file'
  sql_query?: string
  database_url?: string
  dataframe_data?: Record<string, any>
  file_content?: string
  filename?: string
  analysis_name: string
}

export interface AIAnalysisResponse {
  dashboard_id: number
  dashboard_name: string
  analysis_results: Record<string, any>
  data_source_type?: string
  filename?: string
  created_at: string
}

export interface FileUploadAnalysisResponse {
  dashboard_id: number
  dashboard_name: string
  analysis_results: Record<string, any>
  filename: string
  created_at: string
}

export interface ChatEditResponse {
  success: boolean
  operations_executed: number
  summary: string
  results: Array<{ action: string; component_id?: number; title?: string; status: string }>
  errors: string[]
  updated_components: Array<{
    id: number
    component_type: string
    title: string
    data_source: Record<string, any>
    visualization_config: Record<string, any>
    position: Record<string, any>
  }>
}

export const dashboardAPI = {
  // Dashboard management
  async createDashboard(dashboard: DashboardCreate): Promise<DashboardResponse> {
    try {
      console.log('Creating dashboard:', dashboard)
      const response = await apiClient.post('/dashboards/create', dashboard)
      console.log('Dashboard created successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error('Failed to create dashboard:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to create dashboard. Please try again.')
    }
  },

  async createDashboardFromTables(dashboard: DashboardCreateFromTables): Promise<DashboardTaskResponse> {
    try {
      console.log('Creating dashboard:', dashboard)
      const response = await apiClient.post('/dashboards/analyze-tables', dashboard)
      console.log('Dashboard task initiated:', response.data)
      return response.data
    } catch (error: any) {
      console.error('Failed to create dashboard:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to create dashboard. Please try again.')
    }
  },

  async getDashboardTaskStatus(taskId: string): Promise<DashboardTaskResponse> {
    try {
      const response = await apiClient.get(`/dashboards/tasks/${taskId}`)
      return response.data
    } catch (error: any) {
      console.error('Failed to get task status:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to get task status. Please try again.')
    }
  },

  async getDashboards(skip: number = 0, limit: number = 20, search?: string): Promise<PaginatedResponse> {
    try {
      const params = new URLSearchParams({
        skip: skip.toString(),
        limit: limit.toString()
      })

      if (search && search.trim()) {
        params.append('search', search.trim())
      }

      console.log('Fetching dashboards with params:', params.toString())
      const response = await apiClient.get(`/dashboards/?${params.toString()}`)
      console.log('Dashboards fetched successfully:', response.data)

      // Transform backend response to frontend format
      const transformedDashboards = (response.data.dashboards || []).map((dash: any) => ({
        id: dash.id,
        name: dash.name,
        description: dash.description,
        layout_config: dash.layout_config || {},
        data_filters: dash.data_filters || {},
        is_public: dash.is_public || false,
        created_by: dash.created_by || 'unknown',
        created_at: dash.created_at,
        updated_at: dash.updated_at,
        data_source: dash.data_source || 'unknown'
      }))

      return {
        dashboards: transformedDashboards,
        pagination: response.data.pagination || {
          skip,
          limit,
          total: transformedDashboards.length,
          has_more: false
        },
        metadata: response.data.metadata || {}
      }
    } catch (error: any) {
      console.error('Failed to fetch dashboards:', error)
      if (error.response?.status === 401) {
        // Clear invalid token
        localStorage.removeItem('access_token')
        throw new Error('Authentication required. Please log in again.')
      }
      // Return empty response instead of throwing to prevent UI crashes
      return {
        dashboards: [],
        pagination: {
          skip,
          limit,
          total: 0,
          has_more: false
        },
        metadata: {}
      }
    }
  },

  async getDashboard(dashboardId: number): Promise<DashboardResponse> {
    try {
      // console.log('Fetching dashboard:', dashboardId)
      const response = await apiClient.get(`/dashboards/${dashboardId}`)
      console.log('Dashboard fetched successfully:', response.data)

      // Transform backend response to frontend format
      const dashboardData = response.data
      return {
        id: dashboardData.id,
        name: dashboardData.name,
        description: dashboardData.description,
        layout_config: dashboardData.layout_config || {},
        data_filters: dashboardData.data_filters || {},
        is_public: dashboardData.is_public || false,
        created_by: dashboardData.created_by || 'unknown',
        created_at: dashboardData.created_at,
        updated_at: dashboardData.updated_at,
        analysis_results: dashboardData.analysis_results,
        data_source: dashboardData.data_source,
        components: dashboardData.components
      }
    } catch (error: any) {
      console.error(`Failed to fetch dashboard ${dashboardId}:`, error)

      if (error.response?.status === 404) {
        throw new Error('Dashboard not found')
      }
      if (error.response?.status === 403) {
        throw new Error('You do not have permission to access this dashboard')
      }

      if (error.response?.status === 401) {
        // Clear invalid token
        localStorage.removeItem('access_token')
        throw new Error('Please log in to access this dashboard')
      }


      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }

      throw new Error('Failed to load dashboard. Please try again.')
    }
  },

  async getDashboardRecommendations(regenerate: boolean = false): Promise<{
    recommendations: Array<{
      recommendation: string
      description: string
      tables: string[]
      kpis?: string[]
      complexity: string
      business_value: string
    }>
  }> {
    try {
      let url = '/dashboards/discover/recommendations'
      if (regenerate) {
        url += '?regenerate=true'
      }
      const response = await apiClient.get(url)

      return {
        recommendations: response.data.recommendations || []
      }
    } catch (error: any) {
      console.error('Failed to fetch dashboard recommendations:', error)
      if (error.response?.status === 401) {
        localStorage.removeItem('access_token')
        throw new Error('Authentication required. Please log in again.')
      }
      return {
        recommendations: []
      }
    }
  },

  // *** MODIFIED FUNCTION ***
  async getDashboardComponents(dashboardId: number): Promise<ComponentResponse[]> {
    try {
      // --- Try to fetch components from the dedicated endpoint ---
      console.log('Fetching components for dashboard:', dashboardId)
      const response = await apiClient.get(`/dashboard-components/?dashboard_id=${dashboardId}`)
      console.log('Components fetched successfully:', response.data)

      const components = response.data.components || response.data || []

      if (components.length > 0) {
        // --- Components found, map and return them ---
        return components.map((comp: any) => ({
          id: comp.id,
          dashboard_id: comp.dashboard_id,
          component_type: comp.component_type,
          title: comp.title,
          data_source: comp.data_source || {},
          visualization_config: comp.visualization_config || {},
          position: comp.position || { x: 0, y: 0, w: 4, h: 3 },
          created_by: comp.created_by || 'unknown',
          created_at: comp.created_at,
          updated_at: comp.updated_at
        }))
      }

      // --- Endpoint returned [], but didn't fail. Fall through to AI parsing. ---
      console.log('No components found, attempting to parse AI dashboard.')

    } catch (error: any) {
      // --- Endpoint failed (e.g., 404). This is expected for AI dashboards. ---
      console.warn(`Component endpoint failed for dashboard ${dashboardId}, attempting to parse AI dashboard. Error:`, error.message)
    }

    // --- AI PARSING LOGIC (Runs if try succeeds with [] or if try fails) ---
    try {
      const dashboardData = await this.getDashboard(dashboardId)

      const aiComponents: any[] = []

      if (dashboardData.analysis_results) {
        const layout = dashboardData.analysis_results.layout_config?.components
        const visualizations = dashboardData.analysis_results.visualizations || []
        const kpis = dashboardData.analysis_results.kpis || []

        // --- NEW: Parse metrics ---
        const metrics = dashboardData.analysis_results.metrics || []

        // --- Manually add metrics as components ---
        if (metrics.length > 0) {
          console.log('Parsing metrics from AI analysis')
          metrics.forEach((metric: any, index: number) => {
            aiComponents.push({
              id: `metric_${index}`,
              dashboard_id: dashboardId,
              component_type: 'metric', // New type
              title: metric.name,
              data_source: { type: 'analysis' },
              visualization_config: {
                type: 'metric',
                title: metric.name,
                value: metric.value,
                formula: metric.formula
              },
              position: { x: 0, y: 0, w: 3, h: 1 }, // Default position
              created_by: 'ai_system',
              created_at: dashboardData.created_at,
              updated_at: dashboardData.updated_at
            })
          })
        }
        // --- END NEW METRIC LOGIC ---

        if (layout && Array.isArray(layout)) {
          // --- Preferred Method: Use layout_config ---
          console.log('Using layout_config to build dashboard components')
          layout.forEach((compLayout: any) => {
            const position = compLayout.position || { x: 0, y: 0, w: 4, h: 3 }

            if (compLayout.component_type === 'kpi' && compLayout.config?.kpi_id != null) {
              // This is a KPI
              const kpi = kpis[compLayout.config.kpi_id]
              if (kpi) {
                aiComponents.push({
                  id: `kpi_${compLayout.config.kpi_id}`,
                  dashboard_id: dashboardId,
                  component_type: 'kpi',
                  title: kpi.name,
                  data_source: { type: 'analysis' },
                  visualization_config: {
                    type: 'kpi',
                    title: kpi.name,
                    value: kpi.value,
                    formula: kpi.formula,
                    method: kpi.method
                  },
                  position: position,
                  created_by: 'ai_system',
                  created_at: dashboardData.created_at,
                  updated_at: dashboardData.updated_at
                })
              }
            } else if (compLayout.config?.viz_id != null) {
              // This is a Visualization
              const viz = visualizations[compLayout.config.viz_id]
              if (viz) {
                aiComponents.push({
                  id: `ai_${compLayout.config.viz_id}`,
                  dashboard_id: dashboardId,
                  component_type: viz.type,
                  title: viz.title,
                  data_source: { type: 'analysis', analysis_id: viz.id },
                  visualization_config: {
                    type: viz.type,
                    title: viz.title,
                    chart_data: viz.visualization_data?.chart_data,
                    html_content: viz.html_content,
                    business_question: viz.business_question,
                    config: viz.config
                  },
                  position: position,
                  created_by: 'ai_system',
                  created_at: dashboardData.created_at,
                  updated_at: dashboardData.updated_at
                })
              }
            }
          })

        } else {
          // --- Fallback Method: No layout_config. ---
          console.log('No layout_config found, generating fallback layout')

          if (kpis.length > 0) {
            kpis.forEach((kpi: any, index: number) => {
              aiComponents.push({
                id: `kpi_${index}`,
                dashboard_id: dashboardId,
                component_type: 'kpi',
                title: kpi.name,
                data_source: { type: 'analysis', analysis_id: `kpi_${index}` },
                visualization_config: {
                  type: 'kpi',
                  title: kpi.name,
                  value: kpi.value,
                  formula: kpi.formula,
                  method: kpi.method
                },
                position: {
                  x: (index * 3) % 12,
                  y: Math.floor((index * 3) / 12) * 2,
                  w: 3,
                  h: 2
                },
                created_by: 'ai_system',
                created_at: dashboardData.created_at,
                updated_at: dashboardData.updated_at
              })
            })
          }

          if (visualizations.length > 0) {
            const kpiRows = kpis.length > 0 ? 2 : 0

            visualizations.forEach((viz: any, index: number) => {
              aiComponents.push({
                id: `ai_${viz.id || index}`,
                dashboard_id: dashboardId,
                component_type: viz.type,
                title: viz.title,
                data_source: { type: 'analysis', analysis_id: viz.id },
                visualization_config: {
                  type: viz.type,
                  title: viz.title,
                  chart_data: viz.visualization_data?.chart_data,
                  html_content: viz.html_content,
                  business_question: viz.business_question,
                  config: viz.config
                },
                position: {
                  x: (index % 3) * 4,
                  y: kpiRows + (Math.floor(index / 3) * 3),
                  w: 4,
                  h: 3
                },
                created_by: 'ai_system',
                created_at: dashboardData.created_at,
                updated_at: dashboardData.updated_at
              })
            })
          }
        }
      }

      return aiComponents
    } catch (parseError) {
      console.error('Failed to fetch or parse AI dashboard components:', parseError)
      return [] // Return empty if parsing also fails
    }
  },
  // *** END MODIFIED FUNCTION ***

  async updateDashboard(dashboardId: number, updates: Partial<DashboardCreate>): Promise<DashboardResponse> {
    try {
      console.log('Updating dashboard:', dashboardId, updates)
      const response = await apiClient.put(`/dashboards/${dashboardId}`, updates)
      console.log('Dashboard updated successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error(`Failed to update dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to update dashboard. Please try again.')
    }
  },

  async deleteDashboard(dashboardId: number): Promise<void> {
    try {
      console.log('Deleting dashboard:', dashboardId)
      await apiClient.delete(`/dashboards/${dashboardId}`)
      console.log('Dashboard deleted successfully')
    } catch (error: any) {
      console.error(`Failed to delete dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to delete dashboard. Please try again.')
    }
  },

  // AI Analysis functions
  async generateAIAnalysisDashboard(dataSource: string = "unified_data", dashboardName?: string): Promise<AIAnalysisResponse> {
    try {
      console.log('Generating AI analysis dashboard for data source:', dataSource)
      const params: any = { data_source: dataSource }
      if (dashboardName) {
        params.dashboard_name = dashboardName
      }

      const response = await apiClient.post('/dashboards/ai-analysis', null, { params })
      console.log('AI analysis dashboard generated successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error('Failed to generate AI analysis:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('AI analysis service is currently unavailable. Please try again later.')
    }
  },

  async analyzeUploadedData(file: File, dashboardName?: string): Promise<FileUploadAnalysisResponse> {
    try {
      console.log('Starting file upload analysis for:', file.name, 'Size:', file.size)
      const formData = new FormData()
      formData.append('file', file)

      if (dashboardName) {
        formData.append('dashboard_name', dashboardName)
      }

      const response = await uploadClient.post('/dashboards/analyze-upload', formData, {
        timeout: 300000, // 5 minutes timeout
        onUploadProgress: (progressEvent) => {
          const progress = progressEvent.total ? (progressEvent.loaded / progressEvent.total) * 100 : 0
          console.log(`Upload progress: ${progress.toFixed(2)}%`)
        }
      })

      console.log('File analysis completed successfully:', response.data)


      // Transform response to match frontend expectations
      return {
        dashboard_id: response.data.dashboard_id,
        dashboard_name: response.data.dashboard_name || `Analysis: ${file.name}`,
        analysis_results: response.data.analysis_results || {},
        filename: file.name,
        created_at: response.data.created_at || new Date().toISOString()
      }
    } catch (error: any) {
      console.error('Failed to analyze uploaded data:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error(`Failed to analyze the uploaded file: ${error.message || 'Please check the file format and try again.'}`)
    }
  },

  async analyzeDataFromSQL(sqlQuery: string, analysisName: string, databaseUrl?: string): Promise<AIAnalysisResponse> {
    try {

      console.log('Starting SQL analysis:', analysisName)

      const request: DataAnalysisRequest = {
        data_source_type: 'sql_query',
        sql_query: sqlQuery,
        database_url: databaseUrl,
        analysis_name: analysisName
      }

      const response = await apiClient.post('/dashboards/analyze-data', request)
      console.log('SQL analysis completed successfully')

      return {
        dashboard_id: response.data.dashboard_id,
        dashboard_name: response.data.dashboard_name || analysisName,
        analysis_results: response.data.analysis_results || {},
        data_source_type: 'sql_query',
        created_at: response.data.created_at || new Date().toISOString()
      }
    } catch (error: any) {
      console.error('Failed to analyze SQL data:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to analyze the SQL query. Please check the syntax and try again.')
    }
  },

  // Component management
  async createComponent(component: DashboardComponentCreate): Promise<ComponentResponse> {
    try {
      console.log('Creating component:', component)
      const response = await apiClient.post('/dashboard-components/', component)
      console.log('Component created successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error('Failed to create component:', error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to create component. Please try again.')
    }
  },

  async updateComponent(componentId: number, updates: Partial<DashboardComponentCreate>): Promise<ComponentResponse> {

    try {
      console.log('Updating component:', componentId, updates)
      const response = await apiClient.put(`/dashboard-components/${componentId}`, updates)
      console.log('Component updated successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error(`Failed to update component ${componentId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to update component. Please try again.')
    }
  },

  async deleteComponent(dashboardId: number, componentId: number): Promise<void> {
    try {
      await apiClient.delete(`/dashboards/${dashboardId}/components/${componentId}`)
    } catch (error: any) {
      console.error(`Failed to delete component ${componentId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to delete component. Please try again.')
    }
  },

  async saveLayout(dashboardId: number, components: { component_id: number; order: number; layout_size: string }[]): Promise<any> {
    try {
      console.log('Saving layout for dashboard:', dashboardId, components)
      const response = await apiClient.put(`/dashboards/${dashboardId}/layout`, { components })
      console.log('Layout saved successfully:', response.data)
      return response.data
    } catch (error: any) {
      console.error(`Failed to save layout for dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to save layout. Please try again.')
    }
  },

  async chatEditDashboard(dashboardId: number, instruction: string): Promise<DashboardTaskResponse> {
    try {
      const response = await apiClient.post(`/dashboards/${dashboardId}/chat-edit`, { instruction })
      return response.data
    } catch (error: any) {
      console.error(`Chat edit failed for dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Chat edit failed. Please try again.')
    }
  },

  async refreshDashboard(dashboardId: number): Promise<any> {
    try {
      const response = await apiClient.post(`/dashboards/${dashboardId}/refresh`)
      return response.data
    } catch (error: any) {
      console.error(`Failed to refresh dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to refresh dashboard data. Please try again.')
    }
  },

  async editComponentWithPrompt(dashboardId: number, componentId: number, instruction: string): Promise<any> {
    try {
      const response = await apiClient.post(
        `/dashboards/${dashboardId}/components/${componentId}/edit-with-prompt`,
        { instruction }
      )
      return response.data
    } catch (error: any) {
      console.error(`Prompt edit failed for component ${componentId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Prompt-based edit failed. Please try again.')
    }
  },

  async batchSaveRechartsConfigs(
    dashboardId: number,
    configs: Array<{ component_id: number; recharts_config: Record<string, any> }>
  ): Promise<any> {
    try {
      const response = await apiClient.patch(
        `/dashboards/${dashboardId}/components/recharts-configs`,
        { configs }
      )
      return response.data
    } catch (error: any) {
      console.error(`Failed to save recharts configs for dashboard ${dashboardId}:`, error)
      if (error.response?.data?.detail) {
        throw new Error(error.response.data.detail)
      }
      throw new Error('Failed to save chart configs. Please try again.')
    }
  }
}