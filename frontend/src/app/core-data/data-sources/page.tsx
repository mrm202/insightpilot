'use client'

import { useState, useEffect } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { DataSource } from '@/lib/types/core-data'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Database, Plus, Edit, Trash2, RefreshCw } from 'lucide-react'
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'

export default function DataSourcesPage() {
  const [sources, setSources] = useState<DataSource[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const { isAuthenticated, loading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login')
      return
    }
    if (isAuthenticated) {
      fetchSources()
    }
  }, [isAuthenticated, authLoading, router])

  const fetchSources = async () => {
    setLoading(true)
    try {
      const data = await coreDataAPI.getDataSources(0, 100)
      setSources(data || [])
    } catch (error) {
      console.error('Failed to fetch data sources:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredSources = sources.filter(source =>
    source.name.toLowerCase().includes(search.toLowerCase())
  )

  const handleDelete = async (id: number) => {
    if (confirm('Are you sure you want to delete this data source?')) {
      try {
        // Note: You would need to implement deleteDataSource in the API
        // await coreDataAPI.deleteDataSource(id)
        setSources(prev => prev.filter(source => source.id !== id))
      } catch (error) {
        console.error('Failed to delete data source:', error)
      }
    }
  }

  const formatDate = (dateString: string | undefined): string => {
    if (!dateString) return 'Never'
    try {
      return new Date(dateString).toLocaleString()
    } catch (error) {
      return 'Invalid Date'
    }
  }

  if (authLoading || loading) {
    return (
      <div className="min-h-screen bg-[#010102] flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-[#3A6FC9]"></div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-[#010102] py-8">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-white">Data Sources</h1>
              <p className="text-gray-300">Manage your connected data sources</p>
            </div>
            <div className="flex items-center space-x-2">
              <Input
                placeholder="Search sources..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-64 bg-dark border-gray-600 text-white"
              />
              <Button 
                onClick={fetchSources}
                className="bg-gray-700 hover:bg-gray-600 text-white"
              >
                <RefreshCw className="h-4 w-4 mr-2" />
                Refresh
              </Button>
              <Button className="bg-gradient-to-r from-[#3A6FC9] to-[#4D72AF] hover:opacity-90">
                <Plus className="h-4 w-4 mr-2" />
                New Source
              </Button>
            </div>
          </div>

          <Card className="bg-gray-800 border-gray-700">
            <CardHeader>
              <CardTitle className="flex items-center text-white">
                <Database className="h-5 w-5 mr-2" />
                Connected Sources ({filteredSources.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow className="border-gray-700">
                    <TableHead className="text-gray-300">Name</TableHead>
                    <TableHead className="text-gray-300">Type</TableHead>
                    <TableHead className="text-gray-300">Status</TableHead>
                    <TableHead className="text-gray-300">Last Sync</TableHead>
                    <TableHead className="text-gray-300">Frequency</TableHead>
                    <TableHead className="text-gray-300">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredSources.map(source => (
                    <TableRow key={source.id} className="border-gray-700">
                      <TableCell className="font-medium text-white">{source.name}</TableCell>
                      <TableCell>
                        <Badge variant="outline" className="border-gray-600 text-gray-300">
                          {source.source_type}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant={source.is_active ? "default" : "secondary"}>
                          {source.is_active ? 'Active' : 'Inactive'}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-gray-300">
                        {formatDate(source.last_sync)}
                      </TableCell>
                      <TableCell className="text-gray-300">{source.sync_frequency}</TableCell>
                      <TableCell className="flex space-x-2">
                        <Button variant="ghost" size="sm" className="text-gray-400 hover:text-white">
                          <Edit className="h-4 w-4" />
                        </Button>
                        <Button 
                          variant="ghost" 
                          size="sm" 
                          className="text-gray-400 hover:text-red-400"
                          onClick={() => handleDelete(source.id)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {filteredSources.length === 0 && (
                <div className="text-center py-8 text-gray-400">
                  No data sources found matching your search.
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}