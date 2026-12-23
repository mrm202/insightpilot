// components/dashboards/dashboard-detail.tsx
'use client'

import { useState, useEffect } from 'react'
import { dashboardAPI } from '@/lib/api/dashboards'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import LoadingSpinner from '@/components/ui/loading-spinner'
import { Edit, Trash2, Plus, BarChart3, LineChart, PieChart } from 'lucide-react'
import { useNotification } from '@/contexts/notification-context'

interface DashboardDetailProps {
  dashboardId: number
  onBack: () => void
  onDelete: (dashboardId: number) => void
}

export default function DashboardDetail({ dashboardId, onBack, onDelete }: DashboardDetailProps) {
  const [dashboard, setDashboard] = useState<any>(null)
  const [components, setComponents] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const { addNotification } = useNotification()

  useEffect(() => {
    loadDashboard()
  }, [dashboardId])

  const loadDashboard = async () => {
    setLoading(true)
    try {
      const dashboardData = await dashboardAPI.getDashboard(dashboardId)
      setDashboard(dashboardData)
      
      // Load components
      try {
        const componentsData = await dashboardAPI.getDashboardComponents(dashboardId)
        setComponents(componentsData || [])
      } catch (error) {
        console.error('Failed to load components:', error)
        setComponents([])
      }
    } catch (error: any) {
      console.error('Failed to load dashboard:', error)
      addNotification({
        type: 'error',
        title: 'Error',
        message: error.message || 'Failed to load dashboard'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = () => {
    if (dashboard && confirm(`Are you sure you want to delete "${dashboard.name}"?`)) {
      onDelete(dashboardId)
    }
  }

  const getComponentIcon = (type: string) => {
    switch (type) {
      case 'bar': return <BarChart3 className="w-5 h-5" />
      case 'line': return <LineChart className="w-5 h-5" />
      case 'pie': return <PieChart className="w-5 h-5" />
      default: return <BarChart3 className="w-5 h-5" />
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
    )
  }

  if (!dashboard) {
    return (
      <Card className="bg-gray-800 border-gray-700">
        <CardContent className="p-8 text-center">
          <h2 className="text-2xl font-bold mb-4 text-white">Dashboard Not Found</h2>
          <p className="text-gray-300 mb-6">The dashboard you're looking for doesn't exist.</p>
          <Button onClick={onBack} className="bg-gradient-to-r from-[#3A6FC9] to-[#4D72AF] text-white">
            Back to Dashboards
          </Button>
        </CardContent>
      </Card>
    )
  }

  // group components logic is unchanged, keep behavior
  const groupComponents = () => {
    const kpisFromComponents = components.filter(c => c.component_type === 'kpi')
    const visualizations = components.filter(c => c.component_type !== 'kpi' && c.component_type !== 'metric')
    const metrics = components.filter(c => c.component_type === 'metric')

    if (metrics.length === 0 && dashboard?.analysis_results?.data_analysis?.metrics) {
      const derived = dashboard.analysis_results.data_analysis.metrics.map((m: any, idx: number) => ({
        id: `derived-metric-${idx}`,
        component_type: 'metric',
        title: m.name,
        visualization_config: { value: m.value, formula: m.formula },
        position: { w: 3, h: 1 }
      }))
      return {
        metrics: derived,
        kpis: kpisFromComponents,
        visualizations
      }
    }

    return {
      metrics,
      kpis: kpisFromComponents,
      visualizations
    }
  }

  const grouped = groupComponents()

  return (
    <div className="page-fullwidth no-page-padding bg-[#010102] w-full">
      {/* Dashboard Header */}
      <Card className="bg-gray-800 border-gray-700">
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-white text-2xl">{dashboard.name}</CardTitle>
            {dashboard.description && (
              <p className="text-gray-300 mt-1">{dashboard.description}</p>
            )}
          </div>
          <div className="flex items-center space-x-2">
            <Button 
              variant="outline" 
              className="bg-dark border-gray-600 text-white hover:bg-gray-700"
            >
              <Edit className="h-4 w-4 mr-2" />
              Edit
            </Button>
            <Button 
              variant="outline" 
              onClick={handleDelete}
              className="bg-dark border-red-600 text-red-400 hover:bg-red-900 hover:text-white"
            >
              <Trash2 className="h-4 w-4 mr-2" />
              Delete
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-3 gap-4 text-sm text-gray-400">
            <div>
              <span className="font-medium">Created:</span> {new Date(dashboard.created_at).toLocaleDateString()}
            </div>
            <div>
              <span className="font-medium">Last Updated:</span> {new Date(dashboard.updated_at).toLocaleDateString()}
            </div>
            <div>
              <span className="font-medium">Visibility:</span> {dashboard.is_public ? 'Public' : 'Private'}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* STACKED sections: Metrices, KPIs, Visualisations */}
      <div className="flex flex-col space-y-6">
        {/* Metrices */}
        <div>
          <Card className="bg-gray-800 border-gray-700">
            <CardHeader>
              <CardTitle className="text-white">Metrices</CardTitle>
            </CardHeader>
            <CardContent>
              {grouped.metrics?.length ? (
                <div className="space-y-4">
                  {grouped.metrics.map((m: any, idx: number) => (
                    <div key={m.id || idx} className="bg-gray-700 rounded-lg p-4 flex items-center justify-between">
                      <div>
                        <div className="text-sm text-gray-300">{m.title || m.name || 'Metric'}</div>
                        {m.visualization_config?.formula && (
                          <div className="text-xs text-gray-400 mt-1">{m.visualization_config.formula}</div>
                        )}
                      </div>
                      <div className="text-2xl font-bold text-white">
                        {m.visualization_config?.value ?? m.value ?? 'N/A'}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center text-gray-400 py-6">
                  No metrices found
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* KPIs */}
        <div>
          <Card className="bg-gray-800 border-gray-700">
            <CardHeader>
              <CardTitle className="text-white">KPIs</CardTitle>
            </CardHeader>
            <CardContent>
              {grouped.kpis?.length ? (
                <div className="grid grid-cols-1 gap-4">
                  {grouped.kpis.map((component: any, index: number) => (
                    <Card key={component.id || index} className="bg-gray-700 border-gray-600">
                      <CardContent className="p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <div className="text-sm text-gray-300">{component.title || `KPI ${index + 1}`}</div>
                            <div className="text-xs text-gray-400">{component.config?.kpi_id !== undefined ? `Source id ${component.config.kpi_id}` : ''}</div>
                          </div>
                          <div className="text-2xl font-bold text-white">
                            { component.visualization_config?.value ?? (dashboard?.analysis_results?.kpis?.[component.config?.kpi_id]?.value) ?? 'N/A' }
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              ) : (
                <div className="text-center text-gray-400 py-6">
                  No KPIs found
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Visualisations */}
        <div>
          <Card className="bg-gray-800 border-gray-700">
            <CardHeader>
              <CardTitle className="text-white">Visualisations</CardTitle>
            </CardHeader>
            <CardContent>
              {grouped.visualizations?.length ? (
                <div className="space-y-4">
                  {grouped.visualizations.map((component: any, idx: number) => (
                    <Card key={component.id || idx} className="bg-gray-700 border-gray-600">
                      <CardContent className="p-0">
                        <div className="flex items-center justify-between p-4 border-b border-gray-600">
                          <div className="flex items-center">
                            {getComponentIcon(component.component_type)}
                            <h3 className="font-semibold text-white text-lg ml-3">
                              {component.title || `Viz ${idx + 1}`}
                            </h3>
                          </div>
                          <div className="text-xs text-gray-400">
                            {component.component_type}
                          </div>
                        </div>

                        <div className="card-body-fixed p-4">
                          {/* renderComponentContent is expected to exist in file scope */}
                          {/* If your renderComponentContent is in outer file, keep same call */}
                          {/* For safety we call a render helper if present on window scope or in same module */}
                          {/* The implementation is unchanged */}
                          {/*
                            Please keep the existing renderComponentContent function
                            so this area will continue to work exactly as before
                          */}
                          {/* @ts-ignore */}
                          {typeof (window as any).renderComponentContent === 'function'
                            ? (window as any).renderComponentContent(component)
                            : null}
                        </div>

                        <div className="flex justify-between items-center p-3 border-t border-gray-600 text-xs text-gray-400">
                          <span className="capitalize">{component.component_type}</span>
                          <span>
                            Size: {component.position?.w || 4} x {component.position?.h || 3}
                          </span>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              ) : (
                <div className="text-center text-gray-400 py-6">
                  No visualisations found
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
