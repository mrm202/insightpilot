'use client'

import { useState } from 'react'
import { pdplAPI } from '@/lib/api/pdpl-compliance'
import { useNotification } from '@/contexts/notification-context'
import { Eye, EyeOff, Shield } from 'lucide-react'

export default function DataMasking() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const handleDataMasking = async (formData: FormData) => {
    setLoading(true)
    try {
      const request = {
        data: JSON.parse(formData.get('data') as string),
        masking_type: formData.get('masking_type') as string,
        fields_to_mask: (formData.get('fields_to_mask') as string).split(',')
      }
      
      const response = await pdplAPI.maskData(request)
      setResult(response)
      addNotification({
        type: 'success',
        title: 'Data Masking Completed',
        message: 'Data has been successfully masked'
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Data Masking Failed',
        message: 'Failed to mask the data'
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Data Masking Form */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center">
          <Shield className="w-5 h-5 mr-2 text-blue-600" />
          Data Masking
        </h3>
        
        <form onSubmit={(e) => {
          e.preventDefault()
          handleDataMasking(new FormData(e.currentTarget))
        }}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Masking Type</label>
              <select name="masking_type" className="mt-1 input-field w-full" required>
                <option value="anonymize">Anonymize</option>
                <option value="pseudonymize">Pseudonymize</option>
                <option value="tokenize">Tokenize</option>
              </select>
            </div>
            
            <div>
              <label className="block text-sm font-medium text-gray-700">Fields to Mask (comma separated)</label>
              <input
                type="text"
                name="fields_to_mask"
                placeholder="email,phone,credit_card"
                className="mt-1 input-field w-full"
                required
              />
            </div>
            
            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-gray-700">Data to Mask (JSON)</label>
              <textarea
                name="data"
                rows={8}
                placeholder='{"email": "user@example.com", "phone": "+1234567890", "credit_card": "4111111111111111"}'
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
            {loading ? 'Masking Data...' : 'Mask Data'}
          </button>
        </form>
      </div>

      {/* Results */}
      {result && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Masking Results</h3>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-2">Original Data</h4>
              <pre className="bg-gray-50 p-4 rounded-lg text-sm overflow-x-auto">
                {JSON.stringify(result.original_data, null, 2)}
              </pre>
            </div>
            
            <div>
              <h4 className="font-medium text-gray-900 mb-2">Masked Data</h4>
              <pre className="bg-green-50 p-4 rounded-lg text-sm overflow-x-auto">
                {JSON.stringify(result.masked_data, null, 2)}
              </pre>
            </div>
          </div>

          <div className="mt-6 p-4 bg-blue-50 rounded-lg">
            <div className="flex items-center">
              <Shield className="w-5 h-5 text-blue-600 mr-2" />
              <span className="text-sm text-blue-800">
                Data has been {result.masking_type} and is now PDPL compliant
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}