export interface ForecastRequest {
  forecast_type: string
  historical_data_range: {
    start_date: string
    end_date: string
  }
  company_parameters: {
    revenue_growth: number
    expense_ratio: number
  }
  confidence_level: number
  scenario_variables?: Record<string, any>
}

export interface RiskAssessmentRequest {
  assessment_type: string
  base_scenario: Record<string, any>
  risk_factors: Array<{
    factor: string
    impact: number
    name?: string
  }>
  simulation_count: number
}

export interface ForecastResponse {
  forecast_id: number
  forecast_type: string
  predictions: Array<Record<string, any>>
  confidence_intervals: Record<string, any>
  model_used: string
  accuracy_metrics: {
    mae?: number
    rmse?: number
  }
  explainability?: Record<string, any>
  ai_recommendation?: {
    insights: string
  }
  warning?: string
  error?: string
  generated_at: string
}