// components/ethical-ai/model-audit.tsx
'use client'

import { useState } from 'react'
import { ethicalAIAPI, ModelAuditRequest } from '@/lib/api/ethical-ai'
import { useNotification } from '@/contexts/notification-context'
import { Shield, FileCheck, AlertCircle } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox' // Assume Checkbox
import LoadingSpinner from '@/components/ui/loading-spinner'

export default function ModelAudit() {
  const [formData, setFormData] = useState<Partial<ModelAuditRequest>>({
    model_id: '',
    audit_scope: ['fairness', 'transparency'],
    regulatory_frameworks: ['EU AI Act']
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const auditScopes = [
    { id: 'fairness', label: 'Fairness & Bias' },
    { id: 'transparency', label: 'Explainability' },
    { id: 'robustness', label: 'Robustness' },
    { id: 'privacy', label: 'Privacy Impact' }
  ]

  const frameworks = [
    'EU AI Act',
    'UAE AI Regulations',
    'OECD AI Principles',
    'IEEE Ethically Aligned Design',
    'Singapore Model AI Governance Framework'
  ]

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const request: ModelAuditRequest = formData as ModelAuditRequest
      const response = await ethicalAIAPI.auditModel(request)
      setResult(response)
      addNotification({
        type: 'success',
        title: 'Model Audit Complete',
        message: `Overall compliance score: ${Math.round(response.overall_score * 100)}%`
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Audit Failed',
        message: 'Please check your inputs and try again'
      })
    } finally {
      setLoading(false)
    }
  }

  const toggleScope = (scope: string) => {
    setFormData(prev => ({
      ...prev,
      audit_scope: (prev.audit_scope || []).includes(scope)
        ? (prev.audit_scope || []).filter(s => s !== scope)
        : [...(prev.audit_scope || []), scope]
    }))
  }

  const toggleFramework = (framework: string) => {
    setFormData(prev => ({
      ...prev,
      regulatory_frameworks: (prev.regulatory_frameworks || []).includes(framework)
        ? (prev.regulatory_frameworks || []).filter(f => f !== framework)
        : [...(prev.regulatory_frameworks || []), framework]
    }))
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center">
          <Shield className="h-5 w-5 mr-2" />
          Model Audit
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Model ID
            </label>
            <Input
              value={formData.model_id || ''}
              onChange={(e) => setFormData(prev => ({ ...prev, model_id: e.target.value }))}
              placeholder="e.g., cash_flow_predictor_v1"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Audit Scope
            </label>
            <div className="space-y-2">
              {auditScopes.map(scope => (
                <label key={scope.id} className="flex items-center p-2 rounded cursor-pointer hover:bg-gray-50">
                  <Checkbox
                    checked={(formData.audit_scope || []).includes(scope.id)}
                    onCheckedChange={() => toggleScope(scope.id)}
                  />
                  <span className="ml-2 text-sm">{scope.label}</span>
                </label>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Regulatory Frameworks
            </label>
            <div className="space-y-2 max-h-40 overflow-y-auto">
              {frameworks.map(framework => (
                <label key={framework} className="flex items-center p-2 rounded cursor-pointer hover:bg-gray-50">
                  <Checkbox
                    checked={(formData.regulatory_frameworks || []).includes(framework)}
                    onCheckedChange={() => toggleFramework(framework)}
                  />
                  <span className="ml-2 text-sm">{framework}</span>
                </label>
              ))}
            </div>
          </div>

          <Button type="submit" disabled={loading} className="w-full">
            {loading ? (
              <>
                <LoadingSpinner />
                <span className="ml-2">Running Audit...</span>
              </>
            ) : (
              'Run Model Audit'
            )}
          </Button>
        </form>

        {result && (
          <div className="mt-8 p-6 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg">
            <h3 className="font-semibold text-lg mb-4 flex items-center">
              <FileCheck className="h-5 w-5 mr-2 text-indigo-600" />
              Audit Report
            </h3>
            
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
              <div className="text-center">
                <div className="text-3xl font-bold text-indigo-600">{Math.round(result.overall_score * 100)}%</div>
                <p className="text-sm text-gray-600 mt-1">Overall Score</p>
              </div>
              <div className="text-center">
                <div className="text-3xl font-bold text-green-600">{result.component_scores?.fairness || 0}%</div>
                <p className="text-sm text-gray-600 mt-1">Fairness</p>
              </div>
              <div className="text-center">
                <div className="text-3xl font-bold text-purple-600">{result.component_scores?.transparency || 0}%</div>
                <p className="text-sm text-gray-600 mt-1">Transparency</p>
              </div>
            </div>

            <div className="space-y-4">
              <div className="flex items-center">
                <span className={`inline-block w-3 h-3 rounded-full mr-2 ${
                  result.compliance_status === 'compliant' ? 'bg-green-500' : 'bg-red-500'
                }`}></span>
                <span className="font-medium">Status: </span>
                <span className={`ml-1 capitalize ${result.compliance_status === 'compliant' ? 'text-green-600' : 'text-red-600'}`}>
                  {result.compliance_status}
                </span>
              </div>
              
              <p className="text-sm text-gray-700">
                Last Audit: {new Date(result.last_audit_date).toLocaleDateString()}
              </p>
            </div>

            {result.issues && result.issues.length > 0 && (
              <div className="mt-6 p-4 bg-red-50 border border-red-200 rounded-lg">
                <h4 className="font-medium text-red-800 mb-2 flex items-center">
                  <AlertCircle className="h-4 w-4 mr-1" />
                  Identified Issues
                </h4>
                <ul className="space-y-1 text-sm text-red-700 list-disc list-inside">
                  {result.issues.map((issue: string, index: number) => (
                    <li key={index}>{issue}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}