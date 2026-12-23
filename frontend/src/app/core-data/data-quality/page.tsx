'use client'

import { useState, useEffect } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { 
  BarChart3, 
  CheckCircle, 
  XCircle, 
  AlertTriangle, 
  Play,
  Filter,
  Download
} from 'lucide-react'
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'

export default function DataQualityPage() {
  const [qualityMetrics, setQualityMetrics] = useState<any>(null)
  const [qualityRules, setQualityRules] = useState<any[]>([])
  const [qualityResults, setQualityResults] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const { isAuthenticated, loading: authLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login')
      return
    }
    if (isAuthenticated) {
      loadQualityData()
    }
  }, [isAuthenticated, authLoading, router])

  const loadQualityData = async () => {
    try {
      const [metricsResponse, rulesResponse, resultsResponse] = await Promise.all([
        coreDataAPI.getDataQualityMetrics(30),
        coreDataAPI.getDataQualityRules(),
        coreDataAPI.getDataQualityResults(7)
      ])
      setQualityMetrics(metricsResponse)
      setQualityRules(rulesResponse || [])
      setQualityResults(resultsResponse || [])
    } catch (error) {
      console.error('Failed to load quality data:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleExecuteQualityCheck = async () => {
    try {
      await coreDataAPI.executeDataQualityCheck()
      await loadQualityData()
    } catch (error) {
      console.error('Failed to execute quality check:', error)
    }
  }

  const getRuleStatusIcon = (successRate: number) => {
    if (successRate >= 0.95) return <CheckCircle className="h-4 w-4 text-green-400" />
    if (successRate >= 0.8) return <AlertTriangle className="h-4 w-4 text-yellow-400" />
    return <XCircle className="h-4 w-4 text-red-400" />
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
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-text-primary">Data Quality Management</h1>
          <p className="mt-2 text-gray-300">
            Monitor and improve data quality across all sources
          </p>
        </div>

        {/* Quality Overview */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <Card className="bg-gradient-to-br from-blue-500/10 to-blue-600/10 border-blue-500/20">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-blue-400">Overall Score</CardTitle>
              <BarChart3 className="h-4 w-4 text-blue-400" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-text-primary">
                {qualityMetrics?.overall_quality_score ? Math.round(qualityMetrics.overall_quality_score * 100) : 'N/A'}%
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-gradient-to-br from-green-500/10 to-green-600/10 border-green-500/20">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-green-400">Active Rules</CardTitle>
              <CheckCircle className="h-4 w-4 text-green-400" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-text-primary">
                {qualityRules.filter(rule => rule.is_active).length}
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-gradient-to-br from-purple-500/10 to-purple-600/10 border-purple-500/20">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-purple-400">Tests Today</CardTitle>
              <Play className="h-4 w-4 text-purple-400" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-text-primary">
                {qualityResults.filter(r => new Date(r.executed_at).toDateString() === new Date().toDateString()).length}
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-gradient-to-br from-orange-500/10 to-orange-600/10 border-orange-500/20">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-orange-400">Issues Found</CardTitle>
              <AlertTriangle className="h-4 w-4 text-orange-400" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-text-primary">
                {qualityMetrics?.anomaly_count || 0}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Actions */}
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-bold text-text-primary">Quality Rules</h2>
          <div className="flex space-x-2">
            <Button variant="outline">
              <Filter className="h-4 w-4 mr-2" />
              Filter
            </Button>
            <Button onClick={handleExecuteQualityCheck}>
              <Play className="h-4 w-4 mr-2" />
              Run Quality Check
            </Button>
            <Button variant="outline">
              <Download className="h-4 w-4 mr-2" />
              Export Report
            </Button>
          </div>
        </div>

        {/* Quality Rules Table */}
        <Card>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rule Name</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Entity Type</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Success Rate</TableHead>
                  <TableHead>Last Checked</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {qualityRules.map((rule) => (
                  <TableRow key={rule.id}>
                    <TableCell className="font-medium">{rule.rule_name}</TableCell>
                    <TableCell>
                      <Badge variant="outline">{rule.rule_type}</Badge>
                    </TableCell>
                    <TableCell>{rule.entity_type}</TableCell>
                    <TableCell>
                      <Badge variant={rule.is_active ? 'default' : 'secondary'}>
                        {rule.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center space-x-2">
                        {getRuleStatusIcon(rule.success_rate)}
                        <span>{Math.round(rule.success_rate * 100)}%</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      {rule.last_checked ? new Date(rule.last_checked).toLocaleString() : 'Never'}
                    </TableCell>
                    <TableCell>
                      <div className="flex space-x-2">
                        <Button size="sm" variant="outline">Edit</Button>
                        <Button size="sm" variant="outline">Test</Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        {/* Recent Quality Results */}
        <Card className="mt-8">
          <CardHeader>
            <CardTitle>Recent Quality Checks</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Execution Time</TableHead>
                  <TableHead>Rules Executed</TableHead>
                  <TableHead>Passed</TableHead>
                  <TableHead>Failed</TableHead>
                  <TableHead>Success Rate</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {qualityResults.slice(0, 10).map((result) => (
                  <TableRow key={result.id}>
                    <TableCell>{new Date(result.executed_at).toLocaleString()}</TableCell>
                    <TableCell>{result.total_rules}</TableCell>
                    <TableCell>{result.passed_rules}</TableCell>
                    <TableCell>{result.failed_rules}</TableCell>
                    <TableCell>
                      <div className="flex items-center space-x-2">
                        {getRuleStatusIcon(result.success_rate)}
                        <span>{Math.round(result.success_rate * 100)}%</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={result.success_rate >= 0.9 ? 'default' : 'destructive'}>
                        {result.success_rate >= 0.9 ? 'Passed' : 'Failed'}
                      </Badge>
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