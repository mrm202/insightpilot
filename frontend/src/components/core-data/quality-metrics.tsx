// components/core-data/quality-metrics.tsx
'use client'

import { useEffect, useState } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { DataQualityMetric } from '@/lib/types/core-data'
import { BarChart3, TrendingUp, AlertCircle, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export default function QualityMetrics() {
  const [metrics, setMetrics] = useState<DataQualityMetric | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const fetchMetrics = async () => {
      try {
        setError(null)
        const data = await coreDataAPI.getDataQualityMetrics(30)
        setMetrics(data)
      } catch (error) {
        console.error('Failed to fetch metrics:', error)
        setError('Failed to load quality metrics')
      } finally {
        setLoading(false)
      }
    }
    fetchMetrics()
  }, [])

  if (loading) {
    return (
      <Card className="h-full">
        <CardContent className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        </CardContent>
      </Card>
    )
  }

  if (error) {
    return (
      <Card className="h-full">
        <CardContent className="flex items-center justify-center h-64">
          <div className="text-center">
            <AlertCircle className="h-8 w-8 text-red-400 mx-auto mb-2" />
            <p className="text-gray-400">{error}</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center text-white">
          <BarChart3 className="h-5 w-5 mr-2" />
          Data Quality Metrics (30 days)
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid grid-cols-2 gap-4">
          <div className="text-center p-4 bg-gray-800 rounded-lg">
            <div className="text-2xl font-bold text-white">
              {metrics ? Math.round(metrics.overall_quality_score * 100) : 0}%
            </div>
            <p className="text-sm text-gray-400 mt-1">Overall Quality</p>
          </div>
          <div className="text-center p-4 bg-gray-800 rounded-lg">
            <div className="text-2xl font-bold text-white">
              {metrics?.anomaly_count || 0}
            </div>
            <p className="text-sm text-gray-400 mt-1">Anomalies</p>
          </div>
        </div>

        <div className="space-y-4">
          <div>
            <div className="flex justify-between text-sm mb-1">
              <span className="text-gray-300">Completeness</span>
              <span className="text-white">{Math.round((metrics?.completeness_score || 0) * 100)}%</span>
            </div>
            <div className="w-full bg-gray-700 rounded-full h-2">
              <div 
                className="bg-green-500 h-2 rounded-full transition-all duration-500"
                style={{ width: `${(metrics?.completeness_score || 0) * 100}%` }}
              ></div>
            </div>
          </div>

          <div>
            <div className="flex justify-between text-sm mb-1">
              <span className="text-gray-300">Accuracy</span>
              <span className="text-white">{Math.round((metrics?.accuracy_score || 0) * 100)}%</span>
            </div>
            <div className="w-full bg-gray-700 rounded-full h-2">
              <div 
                className="bg-blue-500 h-2 rounded-full transition-all duration-500"
                style={{ width: `${(metrics?.accuracy_score || 0) * 100}%` }}
              ></div>
            </div>
          </div>

          <div>
            <div className="flex justify-between text-sm mb-1">
              <span className="text-gray-300">Consistency</span>
              <span className="text-white">{Math.round((metrics?.consistency_score || 0) * 100)}%</span>
            </div>
            <div className="w-full bg-gray-700 rounded-full h-2">
              <div 
                className="bg-purple-500 h-2 rounded-full transition-all duration-500"
                style={{ width: `${(metrics?.consistency_score || 0) * 100}%` }}
              ></div>
            </div>
          </div>
        </div>

        {metrics?.recommendations && metrics.recommendations.length > 0 && (
          <div className="border-t border-gray-700 pt-4">
            <h4 className="text-sm font-medium text-white mb-2 flex items-center">
              <TrendingUp className="h-4 w-4 mr-1" />
              Recommendations
            </h4>
            <ul className="text-xs text-gray-400 space-y-1">
              {metrics.recommendations.slice(0, 3).map((rec, index) => (
                <li key={index} className="flex items-start">
                  <CheckCircle className="h-3 w-3 text-green-400 mr-2 mt-0.5 flex-shrink-0" />
                  {rec}
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  )
}