// app/ethical-ai/page.tsx
'use client'

import { useState } from 'react'
import BiasTest from '@/components/ethical-ai/bias-test'
import ModelAudit from '@/components/ethical-ai/model-audit'
import GovernanceReport from '@/components/ethical-ai/governance-report'
import { Scale, Shield, FileText } from 'lucide-react'

export default function EthicalAIPage() {
  const [activeTab, setActiveTab] = useState<'bias' | 'audit' | 'governance'>('bias')

  const tabs = [
    { id: 'bias', name: 'Bias Testing', icon: Scale },
    { id: 'audit', name: 'Model Audit', icon: Shield },
    { id: 'governance', name: 'Governance Report', icon: FileText }
  ]

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Ethical AI Governance</h1>
          <p className="text-gray-600 mt-2">Ensure AI models are fair, transparent, and compliant</p>
        </div>
      </div>

      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {tabs.map((tab) => {
            const Icon = tab.icon
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`${
                  activeTab === tab.id
                    ? 'border-indigo-500 text-indigo-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                } whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center`}
              >
                <Icon className="w-5 h-5 mr-2" />
                {tab.name}
              </button>
            )
          })}
        </nav>
      </div>

      <div>
        {activeTab === 'bias' && <BiasTest />}
        {activeTab === 'audit' && <ModelAudit />}
        {activeTab === 'governance' && <GovernanceReport />}
      </div>
    </div>
  )
}