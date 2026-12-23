// app/predictive-analytics/risk-assessment/page.tsx
'use client'

import { useState } from 'react'
import { predictiveAnalyticsAPI, RiskAssessmentRequest } from '@/lib/api/predictive-analytics'
import { useNotification } from '@/contexts/notification-context'
import { AlertTriangle, Sliders, Zap } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import LoadingSpinner from '@/components/ui/loading-spinner'

export default function RiskAssessmentPage() {
  const [formData, setFormData] = useState<Partial<RiskAssessmentRequest>>({
    assessment_type: 'monte_carlo',
    simulation_count: 1000
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const request: RiskAssessmentRequest = {
        ...formData,
        base_scenario: { revenue: 1000000, expenses: 700000 },
        risk_factors: [
          { factor: 'market_volatility', impact: 0.15 },
          { factor: 'currency_risk', impact: 0.08 }
        ]
      } as RiskAssessmentRequest

      const response = await predictiveAnalyticsAPI.assessRisk(request)
      setResult(response)
      addNotification({
        type: 'success',
        title: 'Risk Assessment Complete',
        message: `Risk level: ${response.risk_level || 'Medium'}`
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Assessment Failed',
        message: 'Please check your inputs'
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Risk Assessment</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <AlertTriangle className="h-5 w-5 mr-2 text-red-500" />
              Configure Assessment
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              <div>
                <label className="block text-sm font-medium mb-2">Assessment Type</label>
                <Select value={formData.assessment_type} onValueChange={(value) => setFormData(prev => ({ ...prev, assessment_type: value }))}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="monte_carlo">Monte Carlo Simulation</SelectItem>
                    <SelectItem value="sensitivity">Sensitivity Analysis</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-2">Simulation Count</label>
                <Input
                  type="number"
                  value={formData.simulation_count || 1000}
                  onChange={(e) => setFormData(prev => ({ ...prev, simulation_count: parseInt(e.target.value) }))}
                  min={100}
                  max={10000}
                />
              </div>

              <Button type="submit" disabled={loading} className="w-full">
                {loading ? <LoadingSpinner /> : <Sliders className="h-4 w-4 mr-2" />}
                Run Assessment
              </Button>
            </form>
          </CardContent>
        </Card>

        {result && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center">
                <Zap className="h-5 w-5 mr-2" />
                Results
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4 text-center p-4 bg-gray-50 rounded">
                  <div>
                    <p className="text-3xl font-bold text-red-600">{result.risk_level || 'Medium'}</p>
                    <p className="text-sm text-gray-600">Overall Risk</p>
                  </div>
                  <div>
                    <p className="text-3xl font-bold text-blue-600">{result.risk_score}%</p>
                    <p className="text-sm text-gray-600">Risk Score</p>
                  </div>
                </div>

                {result.risk_factors && (
                  <div>
                    <h5 className="font-medium mb-3">Key Risk Factors</h5>
                    <ul className="space-y-2">
                      {result.risk_factors.map((factor: any, index: number) => (
                        <li key={index} className="flex justify-between p-3 bg-gray-100 rounded">
                          <span>{factor.name}</span>
                          <span className="font-medium text-red-600">{factor.impact}%</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {result.recommendations && (
                  <div className="bg-green-50 p-4 rounded border-l-4 border-green-400">
                    <h5 className="font-medium mb-2">Mitigation Recommendations</h5>
                    <ul className="space-y-1 text-sm text-green-700 list-disc list-inside">
                      {result.recommendations.map((rec: string, index: number) => (
                        <li key={index}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}