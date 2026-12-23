// app/security-audit/page.tsx
'use client'

import SecurityEventsTable from '@/components/security-audit/security-events-table'
import AccessLogs from '@/components/security-audit/access-logs'
import { Shield, Activity, FileBarChart } from 'lucide-react'

export default function SecurityAuditPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Security & Audit</h1>
          <p className="text-gray-600 mt-2">Monitor security events, access logs, and compliance</p>
        </div>
        <div className="flex items-center space-x-2 text-red-600">
          <Shield className="h-6 w-6" />
          <span className="font-medium">Security Center</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <SecurityEventsTable />
        <AccessLogs />
      </div>
    </div>
  )
}