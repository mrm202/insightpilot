// app/pdpl-compliance/pdpl-requests/page.tsx
'use client'

import PDPLRequestForm from '@/components/pdpl-compliance/pdpl-request-form'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ShieldCheck, Clock, CheckCircle } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

export default function PDPLRequestsPage() {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">PDPL Requests</h1>
          <p className="text-gray-600">Manage Personal Data Protection Law requests</p>
        </div>
        <div className="flex items-center space-x-2 text-green-600">
          <ShieldCheck className="h-6 w-6" />
          <span className="font-medium">Compliance</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <PDPLRequestForm />
        
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <Clock className="h-5 w-5 mr-2" />
              Request Status
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                <div>
                  <p className="font-medium">Access Request #123</p>
                  <p className="text-sm text-gray-500">John Doe</p>
                </div>
                <Badge variant="secondary">Processing</Badge>
              </div>
              
              <div className="flex items-center justify-between p-4 bg-green-50 rounded-lg">
                <div>
                  <p className="font-medium">Deletion Request #124</p>
                  <p className="text-sm text-gray-500">Jane Smith</p>
                </div>
                <CheckCircle className="h-5 w-5 text-green-500" />
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}