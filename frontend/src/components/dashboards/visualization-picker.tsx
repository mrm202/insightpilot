// src/components/dashboards/visualization-picker.tsx
'use client'

import { useState } from 'react'
import { BarChart3, LineChart, PieChart, AreaChart, ScatterChart, TrendingUp } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

const vizTypes = [
  { id: 'bar', label: 'Bar Chart', icon: BarChart3, description: 'Compare categories with rectangular bars' },
  { id: 'line', label: 'Line Chart', icon: LineChart, description: 'Show trends over time' },
  { id: 'pie', label: 'Pie Chart', icon: PieChart, description: 'Display parts of a whole' },
  { id: 'area', label: 'Area Chart', icon: AreaChart, description: 'Show cumulative trends' },
  { id: 'scatter', label: 'Scatter Plot', icon: ScatterChart, description: 'Show relationships between variables' },
  { id: 'kpi', label: 'KPI Card', icon: TrendingUp, description: 'Display key performance indicators' }
]

interface VisualizationPickerProps {
  onSelect: (type: string, config: any) => void
}

export default function VisualizationPicker({ onSelect }: VisualizationPickerProps) {
  const [selectedType, setSelectedType] = useState('bar')
  const [config, setConfig] = useState({ 
    title: '', 
    xAxis: '', 
    yAxis: '',
    dataSource: 'revenue'
  })

  const handleTypeSelect = (type: string) => {
    setSelectedType(type)
    // Reset config when type changes
    const newConfig = { 
      title: `${type.charAt(0).toUpperCase() + type.slice(1)} Chart`, 
      xAxis: '', 
      yAxis: '',
      dataSource: config.dataSource
    }
    setConfig(newConfig)
    onSelect(type, newConfig)
  }

  const updateConfig = (key: string, value: string) => {
    const newConfig = { ...config, [key]: value }
    setConfig(newConfig)
    onSelect(selectedType, newConfig)
  }

  const selectedViz = vizTypes.find(viz => viz.id === selectedType)

  return (
    <Card className="bg-gray-800 border-gray-700">
      <CardContent className="p-6">
        <h3 className="font-semibold text-white mb-4">Choose Visualization Type</h3>
        
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-6">
          {vizTypes.map(viz => {
            const Icon = viz.icon
            return (
              <Button
                key={viz.id}
                variant={selectedType === viz.id ? 'default' : 'outline'}
                onClick={() => handleTypeSelect(viz.id)}
                className={`h-24 flex flex-col space-y-2 p-3 ${
                  selectedType === viz.id 
                    ? 'bg-blue-purple-gradient text-white' 
                    : 'bg-dark border-gray-600 text-white hover:bg-gray-700'
                }`}
              >
                <Icon className="h-6 w-6" />
                <span className="text-xs font-medium">{viz.label}</span>
                <span className="text-xs opacity-80">{viz.description}</span>
              </Button>
            )
          })}
        </div>

        {selectedViz && (
          <div className="space-y-4 p-4 border border-gray-600 rounded-lg">
            <h4 className="font-medium text-white flex items-center">
              <selectedViz.icon className="w-4 h-4 mr-2" />
              {selectedViz.label} Configuration
            </h4>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label htmlFor="dataSource" className="text-white">Data Source</Label>
                <Select 
                  value={config.dataSource} 
                  onValueChange={(value) => updateConfig('dataSource', value)}
                >
                  <SelectTrigger className="bg-dark border-gray-600 text-white">
                    <SelectValue placeholder="Select data source" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="revenue">Revenue Data</SelectItem>
                    <SelectItem value="expenses">Expenses</SelectItem>
                    <SelectItem value="cash_flow">Cash Flow</SelectItem>
                    <SelectItem value="customers">Customer Data</SelectItem>
                    <SelectItem value="inventory">Inventory</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Label htmlFor="title" className="text-white">Chart Title</Label>
                <Input
                  id="title"
                  placeholder="Enter chart title"
                  value={config.title}
                  onChange={(e) => updateConfig('title', e.target.value)}
                  className="bg-dark border-gray-600 text-white"
                />
              </div>
            </div>

            {selectedType !== 'kpi' && selectedType !== 'pie' && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="xAxis" className="text-white">X-Axis Field</Label>
                  <Input 
                    id="xAxis"
                    placeholder="e.g., month, category, date"
                    value={config.xAxis} 
                    onChange={(e) => updateConfig('xAxis', e.target.value)}
                    className="bg-dark border-gray-600 text-white"
                  />
                </div>
                <div>
                  <Label htmlFor="yAxis" className="text-white">Y-Axis Field</Label>
                  <Input 
                    id="yAxis"
                    placeholder="e.g., revenue, quantity, amount"
                    value={config.yAxis} 
                    onChange={(e) => updateConfig('yAxis', e.target.value)}
                    className="bg-dark border-gray-600 text-white"
                  />
                </div>
              </div>
            )}

            {selectedType === 'pie' && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="category" className="text-white">Category Field</Label>
                  <Input 
                    id="category"
                    placeholder="e.g., product, region"
                    value={config.xAxis} 
                    onChange={(e) => updateConfig('xAxis', e.target.value)}
                    className="bg-dark border-gray-600 text-white"
                  />
                </div>
                <div>
                  <Label htmlFor="value" className="text-white">Value Field</Label>
                  <Input 
                    id="value"
                    placeholder="e.g., sales, percentage"
                    value={config.yAxis} 
                    onChange={(e) => updateConfig('yAxis', e.target.value)}
                    className="bg-dark border-gray-600 text-white"
                  />
                </div>
              </div>
            )}

            <div className="pt-2">
              <Button 
                onClick={() => onSelect(selectedType, config)}
                className="w-full bg-green-gradient text-white"
              >
                Add {selectedViz.label} to Dashboard
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}