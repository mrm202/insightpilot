// components/security-audit/access-logs.tsx
'use client'

import { useEffect, useState } from 'react'
import { securityAPI } from '@/lib/api/security-audit'
import { User, Lock, Clock } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

export default function AccessLogs() {
  const [logs, setLogs] = useState<any[]>([])
  const [query, setQuery] = useState({ start_date: '', end_date: '', resource_type: '' })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchLogs()
  }, [query])

  const fetchLogs = async () => {
    setLoading(true)
    try {
      const data = await securityAPI.getAccessLogs(query, 0, 20)
      setLogs(data)
    } catch (error) {
      console.error('Failed to fetch logs:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = () => {
    fetchLogs()
  }

  if (loading) {
    return (
      <Card className="h-full">
        <CardContent className="flex items-center justify-center h-64">
          Loading access logs...
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center">
          <Lock className="h-5 w-5 mr-2" />
          Access Logs
        </CardTitle>
        <p className="text-sm text-gray-600">Recent user access and permission events</p>
      </CardHeader>
      <CardContent>
        <div className="mb-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Input
              type="date"
              placeholder="Start Date"
              value={query.start_date}
              onChange={(e) => setQuery(prev => ({ ...prev, start_date: e.target.value }))}
            />
            <Input
              type="date"
              placeholder="End Date"
              value={query.end_date}
              onChange={(e) => setQuery(prev => ({ ...prev, end_date: e.target.value }))}
            />
            <Input
              placeholder="Resource Type"
              value={query.resource_type}
              onChange={(e) => setQuery(prev => ({ ...prev, resource_type: e.target.value }))}
            />
          </div>
          <Button onClick={handleSearch} className="w-full md:w-auto">
            <Clock className="h-4 w-4 mr-2" />
            Search Logs
          </Button>
        </div>

        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>User</TableHead>
                <TableHead>Resource</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>IP Address</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Time</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {logs.map((log, index) => (
                <TableRow key={log.id || index}>
                  <TableCell className="font-medium">
                    <div className="flex items-center">
                      <User className="h-4 w-4 mr-2 text-gray-400" />
                      {log.username || log.user_id}
                    </div>
                  </TableCell>
                  <TableCell>{log.resource_type} / {log.resource_id}</TableCell>
                  <TableCell className="capitalize">{log.action}</TableCell>
                  <TableCell>{log.ip_address}</TableCell>
                  <TableCell>
                    {log.success ? (
                      <Badge variant="secondary">Success</Badge>
                    ) : (
                      <Badge variant="destructive">Failed</Badge>
                    )}
                  </TableCell>
                  <TableCell className="text-sm text-gray-500">
                    {new Date(log.timestamp || log.created_at).toLocaleString()}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        {logs.length === 0 && (
          <div className="text-center py-8 text-gray-500">
            No access logs found for the selected criteria.
          </div>
        )}
      </CardContent>
    </Card>
  )
}