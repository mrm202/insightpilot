// components/core-data/data-upload.tsx
'use client'

import { useState } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { useNotification } from '@/contexts/notification-context'
import { Upload, FileSpreadsheet, FileText } from 'lucide-react'
import LoadingSpinner from '@/components/ui/loading-spinner'

export default function DataUpload() {
  const [file, setFile] = useState<File | null>(null)
  const [sourceSystem, setSourceSystem] = useState('')
  const [businessUnit, setBusinessUnit] = useState('')
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState<any>(null)
  const { addNotification } = useNotification()

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0])
    }
  }

  const handleUpload = async () => {
    if (!file) return

    setUploading(true)
    try {
      const uploadResult = await coreDataAPI.uploadFile(file, sourceSystem, businessUnit)
      setResult(uploadResult)
      addNotification({
        type: 'success',
        title: 'Upload Successful',
        message: `Processed ${uploadResult.rows_processed} rows, inserted ${uploadResult.rows_inserted}`
      })
    } catch (error) {
      addNotification({
        type: 'error',
        title: 'Upload Failed',
        message: 'Please try again or contact support'
      })
    } finally {
      setUploading(false)
    }
  }

  const getFileIcon = () => {
    const extension = file?.name.split('.').pop()?.toLowerCase()
    if (extension === 'csv') return <FileSpreadsheet className="h-6 w-6" />
    if (['xlsx', 'xls'].includes(extension || '')) return <FileText className="h-6 w-6" />
    return <FileSpreadsheet className="h-6 w-6" />
  }

  return (
    <div className="space-y-6">
      <div className="card p-6">
        <h3 className="text-lg font-semibold mb-4">Upload Data File</h3>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Select File (CSV/Excel)
            </label>
            <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-gray-400 transition-colors">
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={handleFileChange}
                className="hidden"
                id="file-upload"
              />
              <label htmlFor="file-upload" className="cursor-pointer">
                <Upload className="mx-auto h-12 w-12 text-gray-400 mb-2" />
                <p className="text-sm text-gray-500 mb-1">Click to upload or drag and drop</p>
                <p className="text-xs text-gray-400">CSV or Excel files up to 50MB</p>
              </label>
            </div>
            {file && (
              <div className="mt-4 flex items-center p-3 bg-gray-50 rounded-lg">
                {getFileIcon()}
                <span className="ml-3 truncate flex-1">{file.name}</span>
                <button
                  onClick={() => setFile(null)}
                  className="ml-3 text-red-600 hover:text-red-800"
                >
                  Remove
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Source System
              </label>
              <input
                type="text"
                value={sourceSystem}
                onChange={(e) => setSourceSystem(e.target.value)}
                placeholder="e.g., SAP, Oracle"
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Business Unit
              </label>
              <input
                type="text"
                value={businessUnit}
                onChange={(e) => setBusinessUnit(e.target.value)}
                placeholder="e.g., Finance, HR"
                className="input-field"
              />
            </div>
          </div>

          <button
            onClick={handleUpload}
            disabled={!file || uploading}
            className="w-full btn-primary disabled:opacity-50"
          >
            {uploading ? (
              <>
                <LoadingSpinner />
                <span className="ml-2">Uploading...</span>
              </>
            ) : (
              'Upload File'
            )}
          </button>
        </div>
      </div>

      {result && (
        <div className="card p-6">
          <h3 className="text-lg font-semibold mb-4">Upload Results</h3>
          <div className="space-y-2 text-sm">
            <p><span className="font-medium">Log ID:</span> {result.log_id}</p>
            <p><span className="font-medium">Rows Processed:</span> {result.rows_processed.toLocaleString()}</p>
            <p><span className="font-medium">Rows Inserted:</span> {result.rows_inserted.toLocaleString()}</p>
            <p><span className="font-medium">Quality Score:</span> {Math.round(result.quality_report?.overall_score * 100)}%</p>
            {result.anomalies.length > 0 && (
              <p className="text-red-600"><span className="font-medium">Anomalies:</span> {result.anomalies.length} issues detected</p>
            )}
          </div>
          <a
            href={`/core-data/ingestion/${result.log_id}`}
            className="mt-4 inline-block text-blue-600 hover:text-blue-800 text-sm"
          >
            View Detailed Log
          </a>
        </div>
      )}
    </div>
  )
}