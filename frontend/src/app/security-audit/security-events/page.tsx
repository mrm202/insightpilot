// app/security-audit/security-events/page.tsx
'use client'

import SecurityEventsTable from '@/components/security-audit/security-events-table'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { AlertCircle } from 'lucide-react'

export default function SecurityEventsPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Security Events</h1>
          <p className="text-gray-600">Monitor and manage security incidents</p>
        </div>
      </div>

      <SecurityEventsTable />
    </div>
  )
}