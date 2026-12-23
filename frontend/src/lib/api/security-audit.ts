// lib/api/security-audit.ts
import { apiClient } from './client'

export interface SecurityEventCreate {
  event_type: string
  severity: string
  description: string
  ip_address?: string
  user_agent?: string
  event_data?: Record<string, any>
}

export interface AccessLogQuery {
  user_id?: number
  resource_type?: string
  start_date?: string
  end_date?: string
}

export const securityAPI = {
  async getSecurityEvents(severity?: string, resolved?: boolean, skip: number = 0, limit: number = 100) {
    const params = new URLSearchParams({
      skip: skip.toString(),
      limit: limit.toString()
    })
    if (severity) params.append('severity', severity)
    if (resolved !== undefined) params.append('resolved', resolved.toString())
    
    const response = await apiClient.get(`/security-audit/security-events?${params}`)
    return response.data
  },

  async logSecurityEvent(event: SecurityEventCreate) {
    const response = await apiClient.post('/security-audit/security-events', event)
    return response.data
  },

  async getAccessLogs(query: AccessLogQuery, skip: number = 0, limit: number = 100) {
    const params = new URLSearchParams({
      skip: skip.toString(),
      limit: limit.toString()
    })
    
    const response = await apiClient.post(`/security-audit/access-logs?${params}`, query)
    return response.data
  },

  async getComplianceReport(startDate: Date, endDate: Date) {
    const response = await apiClient.get(
      `/security-audit/compliance-report?start_date=${startDate.toISOString()}&end_date=${endDate.toISOString()}`
    )
    return response.data
  },

  async logAccessEvent(
    resourceType: string,
    resourceId: string,
    action: string,
    ipAddress: string,
    userAgent: string,
    success: boolean = true
  ) {
    const response = await apiClient.post('/security-audit/access-log', {
      resource_type: resourceType,
      resource_id: resourceId,
      action: action,
      ip_address: ipAddress,
      user_agent: userAgent,
      success: success
    })
    return response.data
  },

  async getSecurityDashboardMetrics() {
    const response = await apiClient.get('/security-audit/dashboard-metrics')
    return response.data
  },

  async addThreatIntelligence(threat: any) {
    const response = await apiClient.post('/security-audit/threat-intelligence', threat)
    return response.data
  }
}