// app/admin/system-health/page.tsx
'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { AlertCircle, CheckCircle, Clock, Database, Server } from 'lucide-react'
import {
  Badge
} from '@/components/ui/badge'

const healthData = {
  timestamp: new Date().toLocaleString(),
  services: {
    database: { status: 'healthy', response_time: '45ms' },
    api: { status: 'healthy', uptime: '99.9%' },
    ai_services: { status: 'healthy', models_loaded: 12 },
    authentication: { status: 'healthy', active_sessions: 23 }
  },
  metrics: {
    requests_per_minute: 156,
    error_rate: '0.2%',
    average_response_time: '128ms'
  },
  alerts: [
    { type: 'warning', message: 'High database load detected', timestamp: '2 min ago' },
    {
      type:
        'info', message: 'Model retraining completed successfully', timestamp: '15 min ago'
    }
  ]
}

export default function SystemHealthPage() {
  return (
    <div className="space-y-6 p-6">
      <h1 className="text-2xl font-bold text-white">System Health</h1>

      <Card className="bg-gray-800 border-gray-700 text-white">
        <CardHeader>
          <CardTitle className="flex items-center text-white">
            <Clock className="h-5 w-5 mr-2" />
            Last Check: {healthData.timestamp}

          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {Object.entries(healthData.services).map(([service, data]) => (
              <div key={service} className="text-center p-4 border border-gray-700 rounded-lg">
                <div className="flex items-center justify-center mb-2">

                  {service === 'database' && <Database className="h-6 w-6 mr-2" />}
                  {service === 'api' && <Server className="h-6 w-6 mr-2" />}
                  <Badge variant={data.status === 'healthy' ?
                    'default' : 'destructive'}>
                    {data.status}
                  </Badge>
                </div>
                <h3 className="font-medium capitalize text-white">{service.replace('_', ' ')}</h3>
                {/* <p className="text-sm text-gray-400">
                  {data.response_time || data.uptime || data.models_loaded}
                </p> */}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="bg-gray-800 border-gray-700 text-white">
        <CardHeader>
          <CardTitle className="text-white">Performance Metrics</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-6">

          {Object.entries(healthData.metrics).map(([metric, value]) => (
            <div key={metric} className="text-center p-4 bg-gray-700 rounded-lg">
              <div className="text-2xl font-bold text-blue-400">{value}</div>
              <p className="text-sm text-gray-400 capitalize mt-1">{metric.replace('_', ' ')}</p>
            </div>
          ))}
        </CardContent>

      </Card>

      {healthData.alerts.length > 0 && (
        <Card className="bg-gray-800 border-gray-700 text-white">
          <CardHeader>
            <CardTitle className="flex items-center text-white">
              <AlertCircle className="h-5 w-5 mr-2 text-yellow-400" />
              Recent Alerts ({healthData.alerts.length})
            </CardTitle>
          </CardHeader>

          <CardContent>
            <div className="space-y-3">
              {healthData.alerts.map((alert, index) => (
                <div key={index} className={`flex items-start p-3 rounded-lg ${alert.type === 'warning' ?
                  'bg-yellow-900/50 border-l-4 border-yellow-500' :
                  alert.type === 'info' ?
                    'bg-blue-900/50 border-l-4 border-blue-500' : ''
                  }`}>
                  <div className={`flex-shrink-0 mt-0.5 mr-3 ${alert.type === 'warning' ?
                    'text-yellow-400' : 'text-blue-400'
                    }`}>
                    <AlertCircle className="h-5 w-5" />
                  </div>
                  <div>
                    <p
                      className="text-sm font-medium text-white">{alert.message}</p>
                    <p className="text-xs text-gray-400 mt-1">{alert.timestamp}</p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>

        </Card>
      )}
    </div>
  )
}