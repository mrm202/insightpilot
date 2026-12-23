// app/security-audit/compliance-reports/page.tsx
'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { CalendarIcon } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Download, FileText, Shield } from 'lucide-react'

export default function ComplianceReportsPage() {
  const [dateRange, setDateRange] = useState({ start: '', end: '' })

  const handleGenerate = () => {
    // Placeholder
    console.log('Generating report for', dateRange)
  }

  const reports = [
    { id: 1, title: 'Monthly Compliance Report - March 2024', status: 'completed', generated: '2024-04-01', score: 95 },
    { id: 2, title: 'Quarterly Security Audit - Q1 2024', status: 'processing', generated: '2024-04-05', score: null },
    { id: 3, title: 'Annual PDPL Compliance Review', status: 'completed', generated: '2024-03-28', score: 92 }
  ]

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Compliance Reports</h1>
        <div className="flex items-center space-x-2 text-green-600">
          <Shield className="h-6 w-6" />
          <span className="font-medium">Reports</span>
        </div>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="flex items-center">
            <FileText className="h-5 w-5 mr-2" />
            Generate New Report
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Input
              type="date"
              value={dateRange.start}
              onChange={(e) => setDateRange(prev => ({ ...prev, start: e.target.value }))}
              placeholder="Start Date"
            />
            <Input
              type="date"
              value={dateRange.end}
              onChange={(e) => setDateRange(prev => ({ ...prev, end: e.target.value }))}
              placeholder="End Date"
            />
            <Button onClick={handleGenerate} className="md:col-span-1">
              <Download className="h-4 w-4 mr-2" />
              Generate Report
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent Reports</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {reports.map(report => (
              <div key={report.id} className="flex items-center justify-between p-4 border rounded-lg hover:bg-gray-50">
                <div className="flex-1">
                  <h4 className="font-medium">{report.title}</h4>
                  <p className="text-sm text-gray-500">Generated: {report.generated}</p>
                </div>
                <div className="flex items-center space-x-4">
                  <Badge variant={report.status === 'completed' ? 'default' : 'secondary'}>
                    {report.status}
                  </Badge>
                  {report.score && (
                    <span className="text-sm font-semibold text-green-600">{report.score}%</span>
                  )}
                  <Button variant="ghost" size="sm">
                    <Download className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}