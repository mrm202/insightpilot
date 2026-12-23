'use client'

import { useState, useEffect } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { 
  Settings, 
  Play, 
  Pause, 
  Edit, 
  Trash2, 
  Plus,
  Clock,
  CheckCircle,
  XCircle
} from 'lucide-react'
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'

export default function DataTransformationsPage() {
  const [transformations, setTransformations] = useState<any[]>([])
  const [transformationLogs, setTransformationLogs] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const { isAuthenticated, loading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login')
      return
    }
    if (isAuthenticated) {
      loadTransformations()
    }
  }, [isAuthenticated, authLoading, router])

  const loadTransformations = async () => {
    try {
      const transformationsResponse: unknown[] = [] // await coreDataAPI.getDataTransformations()
      const logsResponse: unknown[] = [] // await coreDataAPI.getTransformationLogs()
      setTransformations(transformationsResponse as any)
      setTransformationLogs(logsResponse as any)
    } catch (error) {
      console.error('Failed to load transformations:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleExecuteTransformation = async (transformationId: number) => {
    try {
      await coreDataAPI.executeDataTransformation(transformationId)
      await loadTransformations()
    } catch (error) {
      console.error('Failed to execute transformation:', error)
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="h-4 w-4 text-green-400" />
      case 'failed':
        return <XCircle className="h-4 w-4 text-red-400" />
      case 'running':
        return <Clock className="h-4 w-4 text-blue-400 animate-spin" />
      default:
        return <Clock className="h-4 w-4 text-gray-400" />
    }
  }

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-dark flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-purple-gradient"></div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-dark">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-text-primary">Data Transformations</h1>
            <p className="mt-2 text-gray-300">
              Create and manage data transformation workflows
            </p>
          </div>
          <Button className="bg-blue-purple-gradient hover:opacity-90">
            <Plus className="h-4 w-4 mr-2" />
            New Transformation
          </Button>
        </div>

        {/* Transformations Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
          {transformations.map((transformation) => (
            <Card key={transformation.id} className="hover:shadow-lg transition-shadow">
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  <span className="text-lg">{transformation.name}</span>
                  <Badge variant={transformation.is_active ? 'default' : 'secondary'}>
                    {transformation.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-gray-400 mb-4">{transformation.description}</p>
                <div className="flex justify-between items-center">
                  <div className="text-xs text-gray-500">
                    Last run: {transformation.last_run ? new Date(transformation.last_run).toLocaleString() : 'Never'}
                  </div>
                  <div className="flex space-x-2">
                    <Button 
                      size="sm" 
                      onClick={() => handleExecuteTransformation(transformation.id)}
                      disabled={!transformation.is_active}
                    >
                      <Play className="h-3 w-3" />
                    </Button>
                    <Button size="sm" variant="outline">
                      <Edit className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        {/* Transformation Logs */}
        <Card>
          <CardHeader>
            <CardTitle>Transformation Execution Logs</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Transformation</TableHead>
                  <TableHead>Started</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Rows Processed</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {transformationLogs.slice(0, 10).map((log) => (
                  <TableRow key={log.id}>
                    <TableCell className="font-medium">{log.transformation_name}</TableCell>
                    <TableCell>{new Date(log.started_at).toLocaleString()}</TableCell>
                    <TableCell>{log.duration || 'N/A'}</TableCell>
                    <TableCell>
                      <div className="flex items-center space-x-2">
                        {getStatusIcon(log.status)}
                        <Badge variant={log.status === 'completed' ? 'default' : log.status === 'failed' ? 'destructive' : 'secondary'}>
                          {log.status}
                        </Badge>
                      </div>
                    </TableCell>
                    <TableCell>{log.rows_processed?.toLocaleString() || 'N/A'}</TableCell>
                    <TableCell>
                      <Button size="sm" variant="outline">View Details</Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}