'use client'

import { useState } from 'react'
import { pdplAPI } from '@/lib/api/pdpl-compliance'
import { useNotification } from '@/contexts/notification-context'
import { User, FileText, Trash2 } from 'lucide-react'

export default function PDPLRequestForm() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const handlePDPLRequest = async (formData: FormData) => {
    setLoading(true)
    try {
      const request = {
        action_type: formData.get('action_type') as string,
        user_id: formData.get('user_id') as string,
        data_subject: formData.get('data_subject') as string,
        request_details: JSON.parse(formData.get('request_details') as string)
      }
      
      const response = await pdplAPI.processPDPLRequest(request)
      setResult(response)
      addNotification({
        type: 'success',
        title: 'PDPL Request Submitted',
        message: 'Your request has been submitted successfully'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Request Failed',
        message: 'Failed to process PDPL request'
      })
    } finally {
      setLoading(false)
    }
  }

  const requestTypes = [
    { value: 'access', label: 'Data Access', icon: FileText, description: 'Request access to personal data' },
    { value: 'rectification', label: 'Data Rectification', icon: User, description: 'Request correction of personal data' },
    { value: 'deletion', label: 'Data Deletion', icon: Trash2, description: 'Request deletion of personal data' }
  ]

  return (
    <div className="space-y-6">
      {/* PDPL Request Form */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Submit PDPL Request</h3>
        
        <form onSubmit={(e) => {
          e.preventDefault()
          handlePDPLRequest(new FormData(e.currentTarget))
        }}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Request Type</label>
              <div className="mt-2 space-y-2">
                {requestTypes.map((type) => {
                  const Icon = type.icon
                  return (
                    <label key={type.value} className="flex items-start p-3 border border-gray-200 rounded-lg hover:bg-gray-50 cursor-pointer">
                      <input
                        type="radio"
                        name="action_type"
                        value={type.value}
                        className="mt-1 text-blue-600 focus:ring-blue-500"
                        required
                      />
                      <div className="ml-3">
                        <div className="flex items-center">
                          <Icon className="w-4 h-4 mr-2 text-gray-600" />
                          <span className="font-medium text-gray-900">{type.label}</span>
                        </div>
                        <p className="text-sm text-gray-500 mt-1">{type.description}</p>
                      </div>
                    </label>
                  )
                })}
              </div>
            </div>
            
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">User ID</label>
                <input
                  type="text"
                  name="user_id"
                  className="mt-1 input-field w-full"
                  required
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700">Data Subject</label>
                <input
                  type="text"
                  name="data_subject"
                  placeholder="Full name of data subject"
                  className="mt-1 input-field w-full"
                  required
                />
              </div>
            </div>
            
            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-700">Request Details (JSON)</label>
              <textarea
                name="request_details"
                rows={4}
                placeholder='{"reason": "Privacy concerns", "data_categories": ["personal", "contact"]}'
                className="mt-1 input-field w-full font-mono text-sm"
                required
              />
            </div>
          </div>
          
          <button
            type="submit"
            disabled={loading}
            className="mt-4 btn-primary"
          >
            {loading ? 'Submitting Request...' : 'Submit PDPL Request'}
          </button>
        </form>
      </div>

      {/* Results */}
      {result && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Request Status</h3>
          
          <div className="space-y-4">
            <div className="flex justify-between items-center p-4 bg-green-50 rounded-lg">
              <div>
                <p className="font-medium text-green-900">Request ID: {result.request_id}</p>
                <p className="text-sm text-green-700">Status: {result.status}</p>
              </div>
              <div className="text-right">
                <p className="text-sm text-green-700">Estimated Completion</p>
                <p className="font-medium text-green-900">24-48 hours</p>
              </div>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-blue-50 rounded-lg p-4 text-center">
                <FileText className="w-8 h-8 text-blue-600 mx-auto mb-2" />
                <p className="text-sm font-medium text-blue-900">Data Gathering</p>
                <p className="text-xs text-blue-700">In Progress</p>
              </div>
              
              <div className="bg-gray-50 rounded-lg p-4 text-center">
                <User className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-gray-900">Verification</p>
                <p className="text-xs text-gray-700">Pending</p>
              </div>
              
              <div className="bg-gray-50 rounded-lg p-4 text-center">
                <Trash2 className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-gray-900">Completion</p>
                <p className="text-xs text-gray-700">Pending</p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}