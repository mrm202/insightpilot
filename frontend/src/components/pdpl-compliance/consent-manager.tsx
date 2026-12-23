// components/pdpl-compliance/consent-manager.tsx
'use client'

import { useState } from 'react'
import { pdplAPI } from '@/lib/api/pdpl-compliance'
import { useNotification } from '@/contexts/notification-context'
import { CheckCircle, XCircle, Calendar } from 'lucide-react'

interface Consent {
  id: number
  user_id: string
  consent_type: string
  consent_given: boolean
  consent_date: string
  expiration_date?: string
}

export default function ConsentManager() {
  const [consents, setConsents] = useState<Consent[]>([])
  const [loading, setLoading] = useState(false)
  const { addNotification } = useNotification()

  const handleCreateConsent = async (formData: FormData) => {
    setLoading(true)
    try {
      const consent = await pdplAPI.createConsent({
        user_id: formData.get('user_id') as string,
        consent_type: formData.get('consent_type') as string,
        consent_given: formData.get('consent_given') === 'true',
        purpose: formData.get('purpose') as string,
        data_categories: (formData.get('data_categories') as string).split(','),
        expiration_date: formData.get('expiration_date') ? new Date(formData.get('expiration_date') as string) : undefined
      })
      
      setConsents(prev => [...prev, consent])
      addNotification({
        type: 'success',
        title: 'Consent Created',
        message: 'Consent has been successfully created'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Error',
        message: 'Failed to create consent'
      })
    } finally {
      setLoading(false)
    }
  }

  const handleRevokeConsent = async (consentId: number) => {
    try {
      await pdplAPI.revokeConsent(consentId)
      setConsents(prev => prev.filter(c => c.id !== consentId))
      addNotification({
        type: 'success',
        title: 'Consent Revoked',
        message: 'Consent has been successfully revoked'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Error',
        message: 'Failed to revoke consent'
      })
    }
  }

  return (
    <div className="space-y-6">
      {/* Create Consent Form */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Create New Consent</h3>
        <form onSubmit={(e) => {
          e.preventDefault()
          handleCreateConsent(new FormData(e.currentTarget))
        }}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">User ID</label>
              <input
                type="text"
                name="user_id"
                required
                className="mt-1 input-field w-full"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Consent Type</label>
              <select name="consent_type" className="mt-1 input-field w-full" required>
                <option value="marketing">Marketing</option>
                <option value="analytics">Analytics</option>
                <option value="essential">Essential</option>
                <option value="third_party">Third Party</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Consent Given</label>
              <select name="consent_given" className="mt-1 input-field w-full" required>
                <option value="true">Yes</option>
                <option value="false">No</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Purpose</label>
              <input
                type="text"
                name="purpose"
                required
                className="mt-1 input-field w-full"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Data Categories (comma separated)</label>
              <input
                type="text"
                name="data_categories"
                placeholder="personal,financial,contact"
                className="mt-1 input-field w-full"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Expiration Date</label>
              <input
                type="date"
                name="expiration_date"
                className="mt-1 input-field w-full"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="mt-4 btn-primary"
          >
            {loading ? 'Creating...' : 'Create Consent'}
          </button>
        </form>
      </div>

      {/* Consents List */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-6 border-b border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900">Active Consents</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">User ID</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Type</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Date</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {consents.map((consent) => (
                <tr key={consent.id}>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                    {consent.user_id}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 capitalize">
                    {consent.consent_type}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {consent.consent_given ? (
                      <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                        <CheckCircle className="w-3 h-3 mr-1" />
                        Granted
                      </span>
                    ) : (
                      <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-red-100 text-red-800">
                        <XCircle className="w-3 h-3 mr-1" />
                        Denied
                      </span>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    <div className="flex items-center">
                      <Calendar className="w-4 h-4 mr-1" />
                      {new Date(consent.consent_date).toLocaleDateString()}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm">
                    <button
                      onClick={() => handleRevokeConsent(consent.id)}
                      className="text-red-600 hover:text-red-900"
                    >
                      Revoke
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}