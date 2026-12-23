// 'use client'

// import { useState } from 'react'
// import { Button } from '@/components/ui/button'
// import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
// import { Input } from '@/components/ui/input'
// import { Label } from '@/components/ui/label'
// import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
// import { Textarea } from '@/components/ui/textarea'
// import { DashboardComponent, VisualizationConfig, DataSourceConfig } from '@/lib/types/dashboards'
// import { X, Save, Settings } from 'lucide-react'

// interface ComponentEditorProps {
//   component?: Partial<DashboardComponent>
//   onSave: (component: Partial<DashboardComponent>) => void
//   onCancel: () => void
//   isEditing?: boolean
// }

// export default function ComponentEditor({ component, onSave, onCancel, isEditing = false }: ComponentEditorProps) {
//   const [formData, setFormData] = useState<Partial<DashboardComponent>>(
//     component || {
//       title: '',
//       component_type: 'bar',
//       data_source: { type: 'sql', columns: [] },
//       visualization_config: { type: 'bar', title: '' },
//       position: { x: 0, y: 0, w: 4, h: 3 }
//     }
//   )

//   const visualizationTypes = [
//     { value: 'bar', label: 'Bar Chart' },
//     { value: 'line', label: 'Line Chart' },
//     { value: 'pie', label: 'Pie Chart' },
//     { value: 'area', label: 'Area Chart' },
//     { value: 'scatter', label: 'Scatter Plot' },
//     { value: 'kpi', label: 'KPI Card' }
//   ]

//   const dataSourceTypes = [
//     { value: 'sql', label: 'SQL Query' },
//     { value: 'api', label: 'API Endpoint' },
//     { value: 'file', label: 'File Upload' },
//     { value: 'dataframe', label: 'DataFrame' }
//   ]

//   const handleSave = () => {
//     onSave(formData)
//   }

//   const updateVisualizationConfig = (key: string, value: any) => {
//     setFormData(prev => ({
//       ...prev,
//       visualization_config: {
//         ...prev.visualization_config,
//         [key]: value
//       }
//     }))
//   }

//   const updateDataSource = (key: string, value: any) => {
//     setFormData(prev => ({
//       ...prev,
//       data_source: {
//         ...prev.data_source,
//         [key]: value
//       }
//     }))
//   }

//   return (
//     <Card>
//       <CardHeader>
//         <CardTitle className="flex items-center justify-between">
//           <div className="flex items-center">
//             <Settings className="w-5 h-5 mr-2" />
//             {isEditing ? 'Edit Component' : 'Add Component'}
//           </div>
//           <Button variant="ghost" size="sm" onClick={onCancel}>
//             <X className="w-4 h-4" />
//           </Button>
//         </CardTitle>
//       </CardHeader>
//       <CardContent className="space-y-6">
//         {/* Basic Information */}
//         <div className="space-y-4">
//           <h3 className="font-medium">Basic Information</h3>
          
//           <div>
//             <Label htmlFor="title">Component Title</Label>
//             <Input
//               id="title"
//               value={formData.title || ''}
//               onChange={(e) => setFormData(prev => ({ ...prev, title: e.target.value }))}
//               placeholder="Enter component title"
//             />
//           </div>

//           <div>
//             <Label htmlFor="component_type">Visualization Type</Label>
//             <Select
//               value={formData.component_type}
//               onValueChange={(value) => setFormData(prev => ({ ...prev, component_type: value }))}
//             >
//               <SelectTrigger>
//                 <SelectValue placeholder="Select visualization type" />
//               </SelectTrigger>
//               <SelectContent>
//                 {visualizationTypes.map(type => (
//                   <SelectItem key={type.value} value={type.value}>
//                     {type.label}
//                   </SelectItem>
//                 ))}
//               </SelectContent>
//             </Select>
//           </div>
//         </div>

//         {/* Data Source Configuration */}
//         <div className="space-y-4">
//           <h3 className="font-medium">Data Source</h3>
          
//           <div>
//             <Label htmlFor="data_source_type">Data Source Type</Label>
//             <Select
//               value={formData.data_source?.type}
//               onValueChange={(value) => updateDataSource('type', value)}
//             >
//               <SelectTrigger>
//                 <SelectValue placeholder="Select data source type" />
//               </SelectTrigger>
//               <SelectContent>
//                 {dataSourceTypes.map(type => (
//                   <SelectItem key={type.value} value={type.value}>
//                     {type.label}
//                   </SelectItem>
//                 ))}
//               </SelectContent>
//             </Select>
//           </div>

//           {formData.data_source?.type === 'sql' && (
//             <div>
//               <Label htmlFor="sql_query">SQL Query</Label>
//               <Textarea
//                 id="sql_query"
//                 value={formData.data_source?.query || ''}
//                 onChange={(e) => updateDataSource('query', e.target.value)}
//                 placeholder="SELECT * FROM table WHERE ..."
//                 rows={4}
//               />
//             </div>
//           )}

//           {formData.data_source?.type === 'api' && (
//             <div>
//               <Label htmlFor="api_url">API URL</Label>
//               <Input
//                 id="api_url"
//                 value={formData.data_source?.url || ''}
//                 onChange={(e) => updateDataSource('url', e.target.value)}
//                 placeholder="https://api.example.com/data"
//               />
//             </div>
//           )}
//         </div>

//         {/* Visualization Configuration */}
//         <div className="space-y-4">
//           <h3 className="font-medium">Visualization Settings</h3>
          
//           <div className="grid grid-cols-2 gap-4">
//             <div>
//               <Label htmlFor="x_axis">X-Axis Field</Label>
//               <Input
//                 id="x_axis"
//                 value={formData.visualization_config?.xAxis || ''}
//                 onChange={(e) => updateVisualizationConfig('xAxis', e.target.value)}
//                 placeholder="x-axis field name"
//               />
//             </div>

//             <div>
//               <Label htmlFor="y_axis">Y-Axis Field</Label>
//               <Input
//                 id="y_axis"
//                 value={formData.visualization_config?.yAxis || ''}
//                 onChange={(e) => updateVisualizationConfig('yAxis', e.target.value)}
//                 placeholder="y-axis field name"
//               />
//             </div>
//           </div>

//           <div>
//             <Label htmlFor="chart_title">Chart Title</Label>
//             <Input
//               id="chart_title"
//               value={formData.visualization_config?.title || ''}
//               onChange={(e) => updateVisualizationConfig('title', e.target.value)}
//               placeholder="Chart display title"
//             />
//           </div>
//         </div>

//         {/* Position Settings */}
//         <div className="space-y-4">
//           <h3 className="font-medium">Layout Position</h3>
          
//           <div className="grid grid-cols-4 gap-4">
//             <div>
//               <Label htmlFor="position_x">X</Label>
//               <Input
//                 id="position_x"
//                 type="number"
//                 value={formData.position?.x || 0}
//                 onChange={(e) => setFormData(prev => ({
//                   ...prev,
//                   position: { ...prev.position, x: parseInt(e.target.value) }
//                 }))}
//                 min="0"
//               />
//             </div>

//             <div>
//               <Label htmlFor="position_y">Y</Label>
//               <Input
//                 id="position_y"
//                 type="number"
//                 value={formData.position?.y || 0}
//                 onChange={(e) => setFormData(prev => ({
//                   ...prev,
//                   position: { ...prev.position, y: parseInt(e.target.value) }
//                 }))}
//                 min="0"
//               />
//             </div>

//             <div>
//               <Label htmlFor="position_w">Width</Label>
//               <Input
//                 id="position_w"
//                 type="number"
//                 value={formData.position?.w || 4}
//                 onChange={(e) => setFormData(prev => ({
//                   ...prev,
//                   position: { ...prev.position, w: parseInt(e.target.value) }
//                 }))}
//                 min="1"
//                 max="12"
//               />
//             </div>

//             <div>
//               <Label htmlFor="position_h">Height</Label>
//               <Input
//                 id="position_h"
//                 type="number"
//                 value={formData.position?.h || 3}
//                 onChange={(e) => setFormData(prev => ({
//                   ...prev,
//                   position: { ...prev.position, h: parseInt(e.target.value) }
//                 }))}
//                 min="1"
//                 max="12"
//               />
//             </div>
//           </div>
//         </div>

//         {/* Actions */}
//         <div className="flex justify-end space-x-3 pt-4">
//           <Button variant="outline" onClick={onCancel}>
//             Cancel
//           </Button>
//           <Button onClick={handleSave}>
//             <Save className="w-4 h-4 mr-2" />
//             {isEditing ? 'Update' : 'Create'} Component
//           </Button>
//         </div>
//       </CardContent>
//     </Card>
//   )
// }