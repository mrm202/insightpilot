// components/ethical-ai/bias-test.tsx
'use client'

import { useState } from 'react'
import { ethicalAIAPI, BiasTestRequest } from '@/lib/api/ethical-ai'
import { useNotification } from '@/contexts/notification-context'
import { Scale, AlertCircle, CheckCircle, Zap } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import LoadingSpinner from '@/components/ui/loading-spinner'
import { Textarea } from '@/components/ui/textarea' // Assume Textarea

export default function BiasTest() {
  const [formData, setFormData] = useState<Partial<BiasTestRequest>>({
    model_id: '',
    fairness_threshold: 0.8,
    protected_attributes: []
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const request: BiasTestRequest = {
        ...formData,
        test_data: { sample_size: 1000 }, // Placeholder
        protected_attributes: formData.protected_attributes || ['gender', 'age']
      } as BiasTestRequest

      const response = await ethicalAIAPI.testBias(request)
      setResult(response)
      addNotification({
        type: 'success',
        title: 'Bias Test Complete',
        message: `Overall fairness score: ${Math.round(response.overall_fairness_score * 100)}%`
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Bias Test Failed',
        message: 'Please check your inputs and try again'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleAttributeChange = (attribute: string) => {
    setFormData(prev => ({
      ...prev,
      protected_attributes: (prev.protected_attributes || []).includes(attribute)
        ? (prev.protected_attributes || []).filter(a => a !== attribute)
        : [...(prev.protected_attributes || []), attribute]
    }))
  }

  const protectedAttributes = ['gender', 'age', 'ethnicity', 'nationality', 'disability']

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center">
          <Scale className="h-5 w-5 mr-2" />
          Bias Testing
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
              placeholder="e.g., revenue_forecast_v2"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Protected Attributes
            </label>
            <div className="grid grid-cols-2 gap-2">
              {protectedAttributes.map(attr => (
                <label key={attr} className="flex items-center p-2 rounded cursor-pointer hover:bg-gray-50">
                  <input
                    type="checkbox"
                    checked={(formData.protected_attributes || []).includes(attr)}
                    onChange={() => handleAttributeChange(attr)}
                    className="mr-2 text-blue-600"
                  />
                  <span className="text-sm capitalize">{attr}</span>
                </label>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Fairness Threshold
            </label>
            <Input
              type="number"
              step="0.1"
              min="0"
              max="1"
              value={formData.fairness_threshold || 0.8}
              onChange={(e) => setFormData(prev => ({ ...prev, fairness_threshold: parseFloat(e.target.value) }))}
              placeholder="0.8"
              required
            />
            <p className="text-xs text-gray-500 mt-1">Score above this threshold is considered fair (0-1)</p>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Test Data Sample
            </label>
            <Textarea
              placeholder="Describe or paste sample test data JSON..."
              rows={3}
              className="w-full"
            />
          </div>

          <Button type="submit" disabled={loading} className="w-full">
            {loading ? (
              <>
                <LoadingSpinner />
                <span className="ml-2">Running Bias Test...</span>
              </>
            ) : (
              'Run Bias Test'
            )}
          </Button>
        </form>

        {result && (
          <div className="mt-8 space-y-6">
            <h3 className="font-semibold text-lg flex items-center">
              <Zap className="h-5 w-5 mr-2 text-blue-500" />
              Test Results
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-gradient-to-br from-green-50 to-green-100 p-4 rounded-lg">
                <div className="flex items-center mb-2">
                  <CheckCircle className="h-5 w-5 text-green-500 mr-2" />
                  <span className="font-medium">Overall Fairness</span>
                </div>
                <div className="text-3xl font-bold text-green-600">
                  {Math.round(result.overall_fairness_score * 100)}%
                </div>
                {result.bias_detected ? (
                  <p className="text-sm text-green-700 mt-1">No significant bias detected</p>
                ) : (
                  <p className="text-sm text-yellow-700 mt-1">Bias detected - review recommendations</p>
                )}
              </div>

              <div className="bg-white border rounded-lg p-4">
                <h4 className="font-medium mb-3">Attribute Scores</h4>
                <div className="space-y-2">
                  {Object.entries(result.attribute_scores || {}).map(([attr, score]) => {
                    const s = Number(score) || 0
                    return (
                      <div key={attr} className="flex justify-between text-sm">
                        <span className="capitalize">{attr}:</span>
                        <span className={`font-medium ${s > 0.8 ? 'text-green-600' : 'text-red-600'}`}>
                          {Math.round(s * 100)}%
                        </span>
                      </div>
                    )
                  })}
                </div>
              </div>
            </div>

            {result.recommendations && result.recommendations.length > 0 && (
              <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                <div className="flex items-start">
                  <AlertCircle className="h-5 w-5 text-yellow-500 mt-0.5 mr-3 flex-shrink-0" />
                  <div>
                    <h4 className="font-medium text-yellow-800 mb-2">Recommendations</h4>
                    <ul className="space-y-1 text-sm text-yellow-700 list-disc list-inside">
                      {result.recommendations.map((rec: string, index: number) => (
                        <li key={index}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}