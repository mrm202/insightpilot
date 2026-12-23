// components/predictive-analytics/forecast-form.tsx
'use client'

import { useState } from 'react'
import { predictiveAnalyticsAPI, ForecastRequest } from '@/lib/api/predictive-analytics'
import { useNotification } from '@/contexts/notification-context'
import { TrendingUp, DollarSign, Calendar, AlertTriangle } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select' // Assume Select component
import LoadingSpinner from '@/components/ui/loading-spinner'

export default function ForecastForm({ onForecastComplete }: { onForecastComplete: (result: any) => void }) {
  const [formData, setFormData] = useState<Partial<ForecastRequest>>({
    forecast_type: 'cash_flow',
    confidence_level: 0.95
  })
  const [loading, setLoading] = useState(false)
  const { addNotification } = useNotification()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const request: ForecastRequest = {
        ...formData,
        historical_data_range: {
          start_date: formData.historical_data_range?.start_date || '',
          end_date: formData.historical_data_range?.end_date || ''
        },
        company_parameters: {
          revenue_growth: parseFloat(formData.company_parameters?.revenue_growth as any || '0'),
          expense_ratio: parseFloat(formData.company_parameters?.expense_ratio as any || '0')
        }
      } as ForecastRequest

      const result = await predictiveAnalyticsAPI.generateForecast(request)
      onForecastComplete(result)
      addNotification({
        type: 'success',
        title: 'Forecast Generated',
        message: `Generated ${result.forecast_type} forecast with ${Math.round(result.accuracy_metrics?.mae || 0)}% accuracy`
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Forecast Failed',
        message: 'Please check your inputs and try again'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleInputChange = <K extends keyof ForecastRequest>(section: K, field: string, value: any) => {
    setFormData(prev => ({
      ...prev,
      [section]: {
        ...((prev[section] as any) || {}),
        [field]: value
      }
    } as Partial<ForecastRequest>))
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center">
          <TrendingUp className="h-5 w-5 mr-2" />
          Generate Forecast
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Forecast Type
            </label>
            <Select value={formData.forecast_type} onValueChange={(value) => setFormData(prev => ({ ...prev, forecast_type: value }))}>
              <SelectTrigger className="input-field">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="cash_flow">
                  <div className="flex items-center">
                    <DollarSign className="h-4 w-4 mr-2" />
                    Cash Flow
                  </div>
                </SelectItem>
                <SelectItem value="revenue">
                  <div className="flex items-center">
                    <TrendingUp className="h-4 w-4 mr-2" />
                    Revenue
                  </div>
                </SelectItem>
                <SelectItem value="expenses">
                  <div className="flex items-center">
                    <AlertTriangle className="h-4 w-4 mr-2" />
                    Expenses
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Historical Data Range
            </label>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Start Date</label>
                <Input
                  type="date"
                  value={formData.historical_data_range?.start_date || ''}
                  onChange={(e) => handleInputChange('historical_data_range', 'start_date', e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">End Date</label>
                <Input
                  type="date"
                  value={formData.historical_data_range?.end_date || ''}
                  onChange={(e) => handleInputChange('historical_data_range', 'end_date', e.target.value)}
                  required
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Company Parameters
            </label>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Revenue Growth (%)</label>
                <Input
                  type="number"
                  step="0.1"
                  placeholder="e.g., 5.5"
                  value={formData.company_parameters?.revenue_growth || ''}
                  onChange={(e) => handleInputChange('company_parameters', 'revenue_growth', e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Expense Ratio (%)</label>
                <Input
                  type="number"
                  step="0.1"
                  placeholder="e.g., 65.0"
                  value={formData.company_parameters?.expense_ratio || ''}
                  onChange={(e) => handleInputChange('company_parameters', 'expense_ratio', e.target.value)}
                  required
                />
              </div>
            </div>
          </div>

          <div className="flex justify-between items-center pt-4 border-t">
            <label className="text-sm text-gray-600 flex items-center">
              <Calendar className="h-4 w-4 mr-2" />
              Confidence Level: {Math.round((formData.confidence_level || 0.95) * 100)}%
            </label>
            <Button type="submit" disabled={loading} className="btn-primary">
              {loading ? (
                <>
                  <LoadingSpinner />
                  <span className="ml-2">Generating...</span>
                </>
              ) : (
                'Generate Forecast'
              )}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}