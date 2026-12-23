// app/predictive-analytics/page.tsx
'use client'

import { useState } from 'react'
import { predictiveAnalyticsAPI } from '@/lib/api/predictive-analytics'
import { ForecastRequest, RiskAssessmentRequest } from '@/lib/types/predictive-analytics'
import { LineChart, BarChart3, TrendingUp, AlertTriangle } from 'lucide-react'

export default function PredictiveAnalyticsPage() {
  const [activeTab, setActiveTab] = useState<'forecast' | 'risk' | 'scenarios'>('forecast')
  const [loading, setLoading] = useState(false)
  const [forecastResult, setForecastResult] = useState<any>(null)

  const handleForecast = async (formData: FormData) => {
    setLoading(true)
    try {
      const request: ForecastRequest = {
        forecast_type: formData.get('forecast_type') as string,
        historical_data_range: {
          start_date: formData.get('start_date') as string,
          end_date: formData.get('end_date') as string
        },
        company_parameters: {
          revenue_growth: parseFloat(formData.get('revenue_growth') as string),
          expense_ratio: parseFloat(formData.get('expense_ratio') as string)
        },
        confidence_level: 0.95
      }

      const result = await predictiveAnalyticsAPI.generateForecast(request)
      setForecastResult(result)
    } catch (error) {
      console.error('Forecast failed:', error)
    } finally {
      setLoading(false)
    }
  }

  const forecastTypes = [
    { value: 'cash_flow', label: 'Cash Flow', icon: TrendingUp },
    { value: 'revenue', label: 'Revenue', icon: BarChart3 },
    { value: 'expenses', label: 'Expenses', icon: AlertTriangle }
  ]

  return (
    <div className="max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-white">Predictive Analytics</h1>
        <p className="mt-2 text-gray-300">
          Generate financial forecasts and risk assessments using AI models
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-600 mb-8">
        <nav className="-mb-px flex space-x-8">
          {[
            { id: 'forecast', name: 'Financial Forecast', icon: TrendingUp },
            { id: 'risk', name: 'Risk Assessment', icon: AlertTriangle },
            { id: 'scenarios', name: 'Scenario Analysis', icon: BarChart3 }
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`${
                activeTab === tab.id
                  ? 'border-primary-500 text-primary-400'
                  : 'border-transparent text-gray-400 hover:text-white hover:border-gray-500'
              } whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center`}
            >
              <tab.icon className="w-5 h-5 mr-2" />
              {tab.name}
            </button>
          ))}
        </nav>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Input Form */}
        <div className="lg:col-span-1">
          <div className="bg-gray-800 rounded-lg shadow p-6">
            <h2 className="text-lg font-semibold text-white mb-4">
              {activeTab === 'forecast' && 'Forecast Parameters'}
              {activeTab === 'risk' && 'Risk Assessment'}
              {activeTab === 'scenarios' && 'Scenario Setup'}
            </h2>

            {activeTab === 'forecast' && (
              <form onSubmit={(e) => {
                e.preventDefault()
                handleForecast(new FormData(e.currentTarget))
              }}>
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">
                      Forecast Type
                    </label>
                    <div className="space-y-2">
                      {forecastTypes.map((type) => {
                        const Icon = type.icon
                        return (
                          <label key={type.value} className="flex items-center">
                            <input
                              type="radio"
                              name="forecast_type"
                              value={type.value}
                              defaultChecked={type.value === 'cash_flow'}
                              className="text-primary-500 focus:ring-primary-400"
                            />
                            <Icon className="w-4 h-4 ml-2 mr-2 text-gray-400" />
                            <span className="text-sm text-gray-300">{type.label}</span>
                          </label>
                        )
                      })}
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">
                      Historical Data Range
                    </label>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <input
                          type="date"
                          name="start_date"
                          className="w-full border border-gray-600 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500 bg-gray-700 text-white"
                          required
                        />
                        <p className="text-xs text-gray-400 mt-1">Start Date</p>
                      </div>
                      <div>
                        <input
                          type="date"
                          name="end_date"
                          className="w-full border border-gray-600 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500 bg-gray-700 text-white"
                          required
                        />
                        <p className="text-xs text-gray-400 mt-1">End Date</p>
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">
                      Company Parameters
                    </label>
                    <div className="space-y-3">
                      <div>
                        <input
                          type="number"
                          name="revenue_growth"
                          placeholder="Revenue Growth Rate (%)"
                          step="0.1"
                          className="w-full border border-gray-600 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500 bg-gray-700 text-white"
                          required
                        />
                      </div>
                      <div>
                        <input
                          type="number"
                          name="expense_ratio"
                          placeholder="Expense Ratio (%)"
                          step="0.1"
                          className="w-full border border-gray-600 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary-500 bg-gray-700 text-white"
                          required
                        />
                      </div>
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full bg-primary-500 text-white py-2 px-4 rounded-lg hover:bg-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-400 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {loading ? 'Generating Forecast...' : 'Generate Forecast'}
                  </button>
                </div>
              </form>
            )}

            {/* Similar forms for risk assessment and scenario analysis would go here */}
          </div>
        </div>

        {/* Results */}
        <div className="lg:col-span-2">
          <div className="bg-gray-800 rounded-lg shadow p-6">
            <h2 className="text-lg font-semibold text-white mb-4">
              Analysis Results
            </h2>

            {forecastResult ? (
              <div className="space-y-6">
                {/* Forecast Results */}
                <div>
                  <h3 className="text-md font-semibold text-white mb-3">
                    Forecast: {forecastResult.forecast_type}
                  </h3>
                  <div className="bg-gray-700 rounded-lg p-4">
                    <div className="h-64 flex items-center justify-center">
                      <LineChart className="w-16 h-16 text-gray-400" />
                      <p className="ml-4 text-gray-400">Forecast visualization would appear here</p>
                    </div>
                  </div>
                </div>

                {/* Confidence Intervals */}
                <div>
                  <h4 className="font-medium text-white mb-2">Confidence Intervals</h4>
                  <div className="grid grid-cols-3 gap-4">
                    <div className="bg-success-500/10 rounded-lg p-3 text-center">
                      <p className="text-2xl font-bold text-success-400">95%</p>
                      <p className="text-sm text-success-300">Confidence Level</p>
                    </div>
                    <div className="bg-primary-500/10 rounded-lg p-3 text-center">
                      <p className="text-2xl font-bold text-primary-400">
                        {forecastResult.accuracy_metrics?.mae?.toFixed(2) || 'N/A'}
                      </p>
                      <p className="text-sm text-primary-300">Mean Absolute Error</p>
                    </div>
                    <div className="bg-purple-500/10 rounded-lg p-3 text-center">
                      <p className="text-2xl font-bold text-purple-400">
                        {forecastResult.accuracy_metrics?.rmse?.toFixed(2) || 'N/A'}
                      </p>
                      <p className="text-sm text-purple-300">RMSE</p>
                    </div>
                  </div>
                </div>

                {/* AI Recommendations */}
                {forecastResult.ai_recommendation && (
                  <div>
                    <h4 className="font-medium text-white mb-2">AI Recommendations</h4>
                    <div className="bg-primary-500/10 rounded-lg p-4">
                      <p className="text-sm text-primary-300">
                        {forecastResult.ai_recommendation.insights}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-12">
                <TrendingUp className="mx-auto h-12 w-12 text-gray-400" />
                <p className="mt-4 text-gray-400">
                  Configure your analysis parameters and generate insights
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}