'use client'

import { useState } from 'react'
import ConsentManager from '@/components/pdpl-compliance/consent-manager'
import DataMasking from '@/components/pdpl-compliance/data-masking'
import ComplianceDashboard from '@/components/pdpl-compliance/compliance-dashboard'
import PDPLRequestForm from '@/components/pdpl-compliance/pdpl-request-form'
import { Shield, UserCheck, Eye, BarChart3 } from 'lucide-react'

export default function PDPLCompliancePage() {
  const [activeTab, setActiveTab] = useState<'dashboard' | 'consent' | 'masking' | 'requests'>('dashboard')

  const tabs = [
    { id: 'dashboard', name: 'Compliance Dashboard', icon: BarChart3 },
    { id: 'consent', name: 'Consent Management', icon: UserCheck },
    { id: 'masking', name: 'Data Masking', icon: Eye },
    { id: 'requests', name: 'PDPL Requests', icon: Shield }
  ]

  return (
    <div className="max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-white">PDPL Compliance Center</h1>
        <p className="mt-2 text-gray-300">
          Manage UAE Personal Data Protection Law compliance and data privacy
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-600 mb-8">
        <nav className="-mb-px flex space-x-8">
          {tabs.map((tab) => {
            const Icon = tab.icon
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`${
                  activeTab === tab.id
                    ? 'border-primary-500 text-primary-400'
                    : 'border-transparent text-gray-400 hover:text-white hover:border-gray-500'
                } whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center`}
              >
                <Icon className="w-5 h-5 mr-2" />
                {tab.name}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Tab Content */}
      <div>
        {activeTab === 'dashboard' && <ComplianceDashboard />}
        {activeTab === 'consent' && <ConsentManager />}
        {activeTab === 'masking' && <DataMasking />}
        {activeTab === 'requests' && <PDPLRequestForm />}
      </div>
    </div>
  )
}