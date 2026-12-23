'use client'

import { useState } from 'react'
import { ethicalAIAPI } from '@/lib/api/ethical-ai'
import { useNotification } from '@/contexts/notification-context'
import { FileText, Download, Calendar } from 'lucide-react'
import { AlertCircle } from 'lucide-react'

export default function GovernanceReport() {
  const [loading, setLoading] = useState(false)
  const [report, setReport] = useState<any>(null)
  const [selectedModels, setSelectedModels] = useState<string[]>([])
  const { addNotification } = useNotification()

  const availableModels = [
    'forecast-model-001',
    'risk-assessment-002',
    'sentiment-analysis-003',
    'compliance-checker-004'
  ]

  const handleGenerateReport = async () => {
    if (selectedModels.length === 0) {
      addNotification({
        type: 'warning',
        title: 'No Models Selected',
        message: 'Please select at least one model to generate the report'
      })
      return
    }

    setLoading(true)
    try {
      const response = await ethicalAIAPI.generateGovernanceReport(selectedModels)
      setReport(response)
      addNotification({
        type: 'success',
        title: 'Report Generated',
        message: 'Governance report has been successfully generated'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Report Generation Failed',
        message: 'Failed to generate the governance report'
      })
    } finally {
      setLoading(false)
    }
  }

  const toggleModel = (modelId: string) => {
    setSelectedModels(prev =>
      prev.includes(modelId)
        ? prev.filter(id => id !== modelId)
        : [...prev, modelId]
    )
  }

  const downloadReport = () => {
    if (!report) return
    
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `governance-report-${new Date().toISOString().split('T')[0]}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      {/* Model Selection */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center">
          <FileText className="w-5 h-5 mr-2 text-green-600" />
          Generate Governance Report
        </h3>
        
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-3">
            Select Models for Audit
          </label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {availableModels.map((model) => (
              <label key={model} className="flex items-center">
                <input
                  type="checkbox"
                  checked={selectedModels.includes(model)}
                  onChange={() => toggleModel(model)}
                  className="text-blue-600 focus:ring-blue-500"
                />
                <span className="ml-2 text-sm text-gray-700">{model}</span>
              </label>
            ))}
          </div>
        </div>

        <button
          onClick={handleGenerateReport}
          disabled={loading || selectedModels.length === 0}
          className="btn-primary"
        >
          {loading ? 'Generating Report...' : 'Generate Governance Report'}
        </button>
      </div>

      {/* Report Display */}
      {report && (
        <div className="bg-white rounded-lg shadow">
          <div className="p-6 border-b border-gray-200 flex justify-between items-center">
            <h3 className="text-lg font-semibold text-gray-900">Governance Report</h3>
            <button
              onClick={downloadReport}
              className="flex items-center btn-secondary"
            >
              <Download className="w-4 h-4 mr-2" />
              Download Report
            </button>
          </div>
          
          <div className="p-6 space-y-6">
            {/* Summary */}
            <div>
              <h4 className="font-medium text-gray-900 mb-3">Executive Summary</h4>
              <div className="bg-gray-50 rounded-lg p-4">
                <p className="text-sm text-gray-700">
                  This governance report covers {report.audited_models?.length || 0} AI models, 
                  assessing their compliance with ethical AI principles and regulatory frameworks.
                </p>
              </div>
            </div>

            {/* Compliance Overview */}
            <div>
              <h4 className="font-medium text-gray-900 mb-3">Compliance Overview</h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-green-50 rounded-lg p-4 text-center">
                  <div className="text-2xl font-bold text-green-600">
                    {report.compliant_models || 0}
                  </div>
                  <div className="text-sm text-green-600">Compliant Models</div>
                </div>
                <div className="bg-yellow-50 rounded-lg p-4 text-center">
                  <div className="text-2xl font-bold text-yellow-600">
                    {report.models_requiring_attention || 0}
                  </div>
                  <div className="text-sm text-yellow-600">Require Attention</div>
                </div>
                <div className="bg-red-50 rounded-lg p-4 text-center">
                  <div className="text-2xl font-bold text-red-600">
                    {report.non_compliant_models || 0}
                  </div>
                  <div className="text-sm text-red-600">Non-Compliant</div>
                </div>
              </div>
            </div>

            {/* Model Details */}
            {report.model_details && (
              <div>
                <h4 className="font-medium text-gray-900 mb-3">Model Details</h4>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                      <tr>
                        <th className="table-header">Model ID</th>
                        <th className="table-header">Compliance Status</th>
                        <th className="table-header">Last Audit</th>
                        <th className="table-header">Risk Level</th>
                      </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                      {Object.entries(report.model_details).map(([modelId, details]: [string, any]) => (
                        <tr key={modelId}>
                          <td className="table-cell font-medium">{modelId}</td>
                          <td className="table-cell">
                            <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                              details.compliance_status === 'compliant' 
                                ? 'bg-green-100 text-green-800'
                                : details.compliance_status === 'requires_attention'
                                ? 'bg-yellow-100 text-yellow-800'
                                : 'bg-red-100 text-red-800'
                            }`}>
                              {details.compliance_status?.replace('_', ' ') || 'Unknown'}
                            </span>
                          </td>
                          <td className="table-cell">
                            <div className="flex items-center">
                              <Calendar className="w-4 h-4 mr-1 text-gray-400" />
                              {details.last_audit_date 
                                ? new Date(details.last_audit_date).toLocaleDateString()
                                : 'Never'
                              }
                            </div>
                          </td>
                          <td className="table-cell capitalize">{details.risk_level || 'medium'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Recommendations */}
            {report.recommendations && (
              <div>
                <h4 className="font-medium text-gray-900 mb-3">Key Recommendations</h4>
                <div className="space-y-2">
                  {report.recommendations.map((rec: string, index: number) => (
                    <div key={index} className="flex items-start bg-blue-50 rounded-lg p-3">
                      <FileText className="w-4 h-4 text-blue-500 mt-0.5 mr-2 flex-shrink-0" />
                      <span className="text-sm text-blue-800">{rec}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}