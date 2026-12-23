// app/pdpl-compliance/consents/page.tsx
'use client'

import ConsentManager from '@/components/pdpl-compliance/consent-manager'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { CheckCircle, Shield } from 'lucide-react'

export default function ConsentsPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Consent Management</h1>
          <p className="text-gray-600">Manage user data consents and preferences</p>
        </div>
        <div className="flex items-center space-x-2 text-green-600">
          <CheckCircle className="h-6 w-6" />
          <span className="font-medium">Consents</span>
        </div>
      </div>

      <ConsentManager />
    </div>
  )
}