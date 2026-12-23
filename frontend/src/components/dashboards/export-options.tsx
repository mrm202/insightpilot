'use client'

import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Download, FileText, Image, Table, X } from 'lucide-react'

interface ExportOptionsProps {
  dashboardId: number
  dashboardName: string
  onExport: (config: any) => void
  onCancel: () => void
}

export default function ExportOptions({ dashboardId, dashboardName, onExport, onCancel }: ExportOptionsProps) {
  const [exportConfig, setExportConfig] = useState({
    export_format: 'html',
    include_data: true,
    branding_options: {
      include_logo: true,
      include_title: true,
      custom_title: dashboardName
    }
  })

  const formats = [
    { id: 'html', label: 'HTML Report', icon: FileText, description: 'Interactive web page', available: true },
    { id: 'pdf', label: 'PDF Report', icon: Image, description: 'Printable document', available: false },
    { id: 'excel', label: 'Excel Data', icon: Table, description: 'Raw data export', available: false }
  ]

  const handleExport = () => {
    onExport(exportConfig)
  }

  return (
    <Card className="bg-gray-800 border-gray-700">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="flex items-center text-white">
          <Download className="w-5 h-5 mr-2" />
          Export Dashboard
        </CardTitle>
        <Button variant="ghost" size="sm" onClick={onCancel} className="text-gray-400 hover:text-white">
          <X className="w-4 h-4" />
        </Button>
      </CardHeader>
      <CardContent className="space-y-6">
        <div>
          <Label className="text-white mb-3 block">Export Format</Label>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {formats.map(format => {
              const Icon = format.icon
              const isSelected = exportConfig.export_format === format.id
              return (
                <div
                  key={format.id}
                  className={`flex flex-col items-center p-4 border rounded-lg cursor-pointer transition-all ${
                    format.available
                      ? isSelected
                        ? 'bg-blue-900 border-blue-500'
                        : 'bg-gray-700 border-gray-600 hover:bg-gray-600'
                      : 'bg-gray-800 border-gray-700 opacity-50 cursor-not-allowed'
                  }`}
                  onClick={() => format.available && setExportConfig(prev => ({ ...prev, export_format: format.id }))}
                >
                  <Icon className={`w-8 h-8 mb-2 ${
                    format.available 
                      ? isSelected ? 'text-blue-400' : 'text-gray-400'
                      : 'text-gray-500'
                  }`} />
                  <span className="font-medium text-white text-sm">{format.label}</span>
                  <span className="text-xs text-gray-400 text-center mt-1">{format.description}</span>
                  {!format.available && (
                    <span className="text-xs text-yellow-500 mt-1">Coming Soon</span>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        <div className="space-y-4">
          <h3 className="font-medium text-white">Export Options</h3>
          
          <div className="flex items-center space-x-2">
            <Checkbox
              id="include_data"
              checked={exportConfig.include_data}
              onCheckedChange={(checked) => 
                setExportConfig(prev => ({ ...prev, include_data: !!checked }))
              }
            />
            <Label htmlFor="include_data" className="text-white">Include underlying data</Label>
          </div>

          <div className="flex items-center space-x-2">
            <Checkbox
              id="include_logo"
              checked={exportConfig.branding_options.include_logo}
              onCheckedChange={(checked) => 
                setExportConfig(prev => ({
                  ...prev,
                  branding_options: {
                    ...prev.branding_options,
                    include_logo: !!checked
                  }
                }))
              }
            />
            <Label htmlFor="include_logo" className="text-white">Include company logo</Label>
          </div>

          <div className="flex items-center space-x-2">
            <Checkbox
              id="include_title"
              checked={exportConfig.branding_options.include_title}
              onCheckedChange={(checked) => 
                setExportConfig(prev => ({
                  ...prev,
                  branding_options: {
                    ...prev.branding_options,
                    include_title: !!checked
                  }
                }))
              }
            />
            <Label htmlFor="include_title" className="text-white">Include dashboard title</Label>
          </div>

          {exportConfig.branding_options.include_title && (
            <div>
              <Label htmlFor="custom_title" className="text-white">Custom title</Label>
              <Input
                id="custom_title"
                value={exportConfig.branding_options.custom_title}
                onChange={(e) => 
                  setExportConfig(prev => ({
                    ...prev,
                    branding_options: {
                      ...prev.branding_options,
                      custom_title: e.target.value
                    }
                  }))
                }
                placeholder="Enter custom title"
                className="bg-dark border-gray-600 text-white mt-1"
              />
            </div>
          )}
        </div>

        <div className="flex justify-end space-x-3 pt-4 border-t border-gray-700">
          <Button 
            variant="outline" 
            onClick={onCancel}
            className="bg-dark border-gray-600 text-white hover:bg-gray-700"
          >
            Cancel
          </Button>
          <Button 
            onClick={handleExport}
            className="bg-blue-purple-gradient text-white"
          >
            <Download className="w-4 h-4 mr-2" />
            Export Dashboard
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}