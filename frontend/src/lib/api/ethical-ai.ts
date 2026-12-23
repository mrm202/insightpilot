// lib/api/ethical-ai.ts
import { apiClient } from './client'

export interface BiasTestRequest {
  model_id: string
  test_data: Record<string, any>
  protected_attributes: string[]
  fairness_threshold: number
}

export interface ModelAuditRequest {
  model_id: string
  audit_scope: string[]
  regulatory_frameworks: string[]
}

export const ethicalAIAPI = {
  async testBias(request: BiasTestRequest) {
    const response = await apiClient.post('/ethical-ai/bias-test', request)
    return response.data
  },

  async auditModel(request: ModelAuditRequest) {
    const response = await apiClient.post('/ethical-ai/model-audit', request)
    return response.data
  },

  async generateGovernanceReport(modelIds: string[]) {
    const response = await apiClient.post('/ethical-ai/governance-report', { model_ids: modelIds })
    return response.data
  },

  async getComplianceFrameworks() {
    const response = await apiClient.get('/ethical-ai/compliance-frameworks')
    return response.data
  }
}