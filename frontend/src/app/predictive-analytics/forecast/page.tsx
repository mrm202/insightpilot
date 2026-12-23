// app/predictive-analytics/forecast/page.tsx
'use client'

import { useState } from 'react'
import ForecastForm from '@/components/predictive-analytics/forecast-form'
import { Card, CardContent } from '@/components/ui/card'

export default function ForecastPage() {
  const [result, setResult] = useState<any>(null)

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Financial Forecasting</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-1">
          <ForecastForm onForecastComplete={setResult} />
        </div>
        
        {result && (
          <div className="lg:col-span-2">
            <Card>
              <CardContent className="p-6">
                <h3 className="font-semibold mb-4">Forecast Results</h3>
                <pre className="bg-gray-100 p-4 rounded text-sm overflow-auto">
                  {JSON.stringify(result, null, 2)}
                </pre>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  )
}