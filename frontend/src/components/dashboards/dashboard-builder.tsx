// components/dashboards/dashboard-builder.tsx
'use client'

import { useState } from 'react'
import { dashboardAPI } from '@/lib/api/dashboards'
import { useNotification } from '@/contexts/notification-context'
import { Plus, Trash2, Layout, BarChart3, LineChart, PieChart } from 'lucide-react'

interface Dashboard {
  id: number
  name: string
  description?: string
  layout_config: any
  is_public: boolean
  created_at: string
}

interface Component {
  id: string
  type: string
  title: string
  data_source: any
  visualization_config: any
  position: any
}

export default function DashboardBuilder() {
  const [dashboards, setDashboards] = useState<Dashboard[]>([])
  const [currentDashboard, setCurrentDashboard] = useState<Dashboard | null>(null)
  const [components, setComponents] = useState<Component[]>([])
  const [loading, setLoading] = useState(false)
  const { addNotification } = useNotification()

  const visualizationTypes = [
    { type: 'line_chart', name: 'Line Chart', icon: LineChart },
    { type: 'bar_chart', name: 'Bar Chart', icon: BarChart3 },
    { type: 'pie_chart', name: 'Pie Chart', icon: PieChart },
    { type: 'metric', name: 'Metric', icon: Layout }
  ]

  const handleCreateDashboard = async (formData: FormData) => {
    setLoading(true)
    try {
      const dashboard = await dashboardAPI.createDashboard({
        name: formData.get('name') as string,
        description: formData.get('description') as string,
        layout_config: { columns: 4, rows: 6 },
        is_public: formData.get('is_public') === 'true'
      })
      
      setDashboards(prev => [...prev, dashboard])
      setCurrentDashboard(dashboard)
      addNotification({
        type: 'success',
        title: 'Dashboard Created',
        message: 'Dashboard has been successfully created'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Error',
        message: 'Failed to create dashboard'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleAddComponent = async (componentType: string) => {
    const newComponent: Component = {
      id: Math.random().toString(36).substr(2, 9),
      type: componentType,
      title: `${componentType.replace('_', ' ')} Component`,
      data_source: { type: 'sample' },
      visualization_config: {},
      position: { x: 0, y: components.length, w: 2, h: 2 }
    }
    
    setComponents(prev => [...prev, newComponent])
  }

  const handleRemoveComponent = (componentId: string) => {
    setComponents(prev => prev.filter(c => c.id !== componentId))
  }

  return (
    <div className="space-y-6">
      {/* Create Dashboard Form */}
      {!currentDashboard && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Create New Dashboard</h3>
          <form onSubmit={(e) => {
            e.preventDefault()
            handleCreateDashboard(new FormData(e.currentTarget))
          }}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">Dashboard Name</label>
                <input
                  type="text"
                  name="name"
                  required
                  className="mt-1 input-field w-full"
                  placeholder="Financial Overview"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Visibility</label>
                <select name="is_public" className="mt-1 input-field w-full">
                  <option value="false">Private</option>
                  <option value="true">Public</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="block text-sm font-medium text-gray-700">Description</label>
                <textarea
                  name="description"
                  rows={3}
                  className="mt-1 input-field w-full"
                  placeholder="Dashboard description..."
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="mt-4 btn-primary"
            >
              {loading ? 'Creating...' : 'Create Dashboard'}
            </button>
          </form>
        </div>
      )}

      {/* Dashboard Builder */}
      {currentDashboard && (
        <div className="space-y-6">
          {/* Dashboard Header */}
          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex justify-between items-center">
              <div>
                <h2 className="text-xl font-semibold text-gray-900">{currentDashboard.name}</h2>
                {currentDashboard.description && (
                  <p className="text-gray-600 mt-1">{currentDashboard.description}</p>
                )}
              </div>
              <div className="flex space-x-3">
                <button className="btn-secondary">Save</button>
                <button className="btn-primary">Publish</button>
              </div>
            </div>
          </div>

          {/* Visualization Picker */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Add Visualization</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {visualizationTypes.map((viz) => {
                const Icon = viz.icon
                return (
                  <button
                    key={viz.type}
                    onClick={() => handleAddComponent(viz.type)}
                    className="flex flex-col items-center p-4 border border-gray-200 rounded-lg hover:border-blue-500 hover:bg-blue-50 transition-colors"
                  >
                    <Icon className="w-8 h-8 text-gray-600 mb-2" />
                    <span className="text-sm font-medium text-gray-900">{viz.name}</span>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Dashboard Canvas */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Dashboard Canvas</h3>
            
            {components.length === 0 ? (
              <div className="text-center py-12 border-2 border-dashed border-gray-300 rounded-lg">
                <Layout className="mx-auto h-12 w-12 text-gray-400" />
                <p className="mt-4 text-gray-500">Add visualizations to start building your dashboard</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {components.map((component) => {
                  const VizIcon = visualizationTypes.find(v => v.type === component.type)?.icon || Layout
                  return (
                    <div
                      key={component.id}
                      className="border border-gray-200 rounded-lg p-4 relative group"
                    >
                      <div className="flex items-center justify-between mb-3">
                        <div className="flex items-center">
                          <VizIcon className="w-4 h-4 text-gray-600 mr-2" />
                          <span className="text-sm font-medium text-gray-900">
                            {component.title}
                          </span>
                        </div>
                        <button
                          onClick={() => handleRemoveComponent(component.id)}
                          className="opacity-0 group-hover:opacity-100 text-red-600 hover:text-red-900 transition-opacity"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                      
                      <div className="bg-gray-100 rounded h-32 flex items-center justify-center">
                        <p className="text-gray-500 text-sm">Preview: {component.type.replace('_', ' ')}</p>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Existing Dashboards */}
      {dashboards.length > 0 && (
        <div className="bg-white rounded-lg shadow">
          <div className="p-6 border-b border-gray-200">
            <h3 className="text-lg font-semibold text-gray-900">Your Dashboards</h3>
          </div>
          <div className="p-6">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {dashboards.map((dashboard) => (
                <div
                  key={dashboard.id}
                  className="border border-gray-200 rounded-lg p-4 hover:border-blue-500 cursor-pointer transition-colors"
                  onClick={() => setCurrentDashboard(dashboard)}
                >
                  <div className="flex items-center justify-between">
                    <h4 className="font-medium text-gray-900">{dashboard.name}</h4>
                    {dashboard.is_public && (
                      <span className="text-xs bg-green-100 text-green-800 px-2 py-1 rounded-full">
                        Public
                      </span>
                    )}
                  </div>
                  {dashboard.description && (
                    <p className="text-sm text-gray-600 mt-2">{dashboard.description}</p>
                  )}
                  <p className="text-xs text-gray-500 mt-2">
                    Created: {new Date(dashboard.created_at).toLocaleDateString()}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}