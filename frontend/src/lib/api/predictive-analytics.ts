// lib/api/predictive-analytics.ts
import { apiClient } from './client'

export interface ForecastRequest {
  forecast_type: string
  historical_data_range: Record<string, any>
  company_parameters: Record<string, any>
  scenario_variables?: Record<string, any>
  confidence_level: number
}

export interface RiskAssessmentRequest {
  assessment_type: string
  base_scenario: Record<string, any>
  risk_factors: Array<Record<string, any>>
  simulation_count: number
}

export interface ScenarioAnalysisRequest {
  base_case: Record<string, any>
  scenarios: Array<Record<string, any>>
  comparison_metrics: string[]
}

export interface ForecastResponse {
  forecast_id: number
  forecast_type: string
  predictions: Array<Record<string, any>>
  confidence_intervals: Record<string, any>
  model_used: string
  accuracy_metrics: Record<string, number>
  explainability?: Record<string, any>
  ai_recommendation?: Record<string, any>
  warning?: string
  error?: string
  generated_at: string
}

export const predictiveAnalyticsAPI = {
  async generateForecast(request: ForecastRequest): Promise<ForecastResponse> {
    const response = await apiClient.post('/analytics/forecast', request)
    return response.data
  },

  async assessRisk(request: RiskAssessmentRequest) {
    const response = await apiClient.post('/analytics/risk-assessment', request)
    return response.data
  },

  async analyzeScenarios(request: ScenarioAnalysisRequest) {
    const response = await apiClient.post('/analytics/scenario-analysis', request)
    return response.data
  },

  async getForecastModels(skip: number = 0, limit: number = 10) {
    const response = await apiClient.get(`/analytics/models?skip=${skip}&limit=${limit}`)
    return response.data
  },

  async getModelPerformance(modelId: number) {
    const response = await apiClient.get(`/analytics/models/${modelId}/performance`)
    return response.data
  },

  async getPredictionExplainability(predictionId: number) {
    const response = await apiClient.get(`/analytics/explainability/${predictionId}`)
    return response.data
  },

  async retrainModel(modelId: number) {
    const response = await apiClient.post(`/analytics/models/${modelId}/retrain`)
    return response.data
  },

  async getDashboardMetrics() {
    const response = await apiClient.get('/analytics/dashboard/metrics')
    return response.data
  }
}