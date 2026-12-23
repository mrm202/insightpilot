// lib/api/pdpl-compliance.ts
import { apiClient } from './client'

export interface ConsentCreate {
  user_id: string
  consent_type: string
  consent_given: boolean
  purpose: string
  data_categories: string[]
  expiration_date?: Date
}

export interface PDPLRequest {
  action_type: string
  user_id: string
  data_subject: string
  request_details: Record<string, any>
}

export interface DataMaskingRequest {
  data: Record<string, any>
  masking_type: string
  fields_to_mask: string[]
}

export const pdplAPI = {
  async createConsent(consent: ConsentCreate) {
    const response = await apiClient.post('/pdpl-compliance/consents', consent)
    return response.data
  },

  async revokeConsent(consentId: number) {
    const response = await apiClient.post(`/pdpl-compliance/consents/${consentId}/revoke`)
    return response.data
  },

  async getActiveConsents(userId: string) {
    const response = await apiClient.get(`/pdpl-compliance/consents/active?user_id=${userId}`)
    return response.data
  },

  async processPDPLRequest(request: PDPLRequest) {
    const response = await apiClient.post('/pdpl-compliance/pdpl-requests', request)
    return response.data
  },

  async maskData(request: DataMaskingRequest) {
    const response = await apiClient.post('/pdpl-compliance/data-masking', request)
    return response.data
  },

  async checkRetentionCompliance() {
    const response = await apiClient.get('/pdpl-compliance/retention-compliance')
    return response.data
  },

  async classifyDataSensitivity(data: Record<string, any>) {
    const response = await apiClient.post('/pdpl-compliance/data-classification', data)
    return response.data
  },

  async checkDataLocalization(dataFlow: Record<string, any>) {
    const response = await apiClient.post('/pdpl-compliance/localization-check', dataFlow)
    return response.data
  },

  async getComplianceDashboard(days: number = 30) {
    const response = await apiClient.get(`/pdpl-compliance/compliance-dashboard?days=${days}`)
    return response.data
  },

  async executeRetentionPolicies() {
    const response = await apiClient.post('/pdpl-compliance/retention/execute-policies')
    return response.data
  },

  async manageConsentLifecycle() {
    const response = await apiClient.post('/pdpl-compliance/consent-lifecycle/manage')
    return response.data
  }
}