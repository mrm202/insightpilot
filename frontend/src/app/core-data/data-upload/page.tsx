// components/core-data/data-upload.tsx
'use client'

import { useState } from 'react'
import { coreDataAPI } from '@/lib/api/core-data'
import { useNotification } from '@/contexts/notification-context'
import { Upload, FileSpreadsheet, FileText, X } from 'lucide-react'
import { Button } from '@/components/ui/button'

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
      setResult(null) // Clear previous results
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
      
      // Reset form
      setFile(null)
      setSourceSystem('')
      setBusinessUnit('')
      
      // Clear file input
      const fileInput = document.getElementById('file-upload') as HTMLInputElement
      if (fileInput) fileInput.value = ''
      
    } catch (error: any) {
      console.error('Upload failed:', error)
      addNotification({
        type: 'error',
        title: 'Upload Failed',
        message: error.response?.data?.detail || 'Please try again or contact support'
      })
    } finally {
      setUploading(false)
    }
  }

  const removeFile = () => {
    setFile(null)
    setResult(null)
    const fileInput = document.getElementById('file-upload') as HTMLInputElement
    if (fileInput) fileInput.value = ''
  }

  const getFileIcon = () => {
    const extension = file?.name.split('.').pop()?.toLowerCase()
    if (extension === 'csv') return <FileSpreadsheet className="h-6 w-6 text-green-400" />
    if (['xlsx', 'xls'].includes(extension || '')) return <FileText className="h-6 w-6 text-blue-400" />
    return <FileSpreadsheet className="h-6 w-6 text-gray-400" />
  }

  return (
    <div className="space-y-6">
      <div className="bg-gray-800 rounded-lg border border-gray-700 p-6">
        <h3 className="text-lg font-semibold text-white mb-4">Upload Data File</h3>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              Select File (CSV/Excel)
            </label>
            <div className="border-2 border-dashed border-gray-600 rounded-lg p-6 text-center hover:border-gray-500 transition-colors">
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={handleFileChange}
                className="hidden"
                id="file-upload"
                disabled={uploading}
              />
              <label htmlFor="file-upload" className={`cursor-pointer ${uploading ? 'opacity-50 cursor-not-allowed' : ''}`}>
                <Upload className="mx-auto h-12 w-12 text-gray-400 mb-2" />
                <p className="text-sm text-gray-300 mb-1">Click to upload or drag and drop</p>
                <p className="text-xs text-gray-400">CSV or Excel files</p>
              </label>
            </div>
            {file && (
              <div className="mt-4 flex items-center p-3 bg-gray-700 rounded-lg">
                {getFileIcon()}
                <span className="ml-3 truncate flex-1 text-white">{file.name}</span>
                <button
                  onClick={removeFile}
                  className="ml-3 text-red-400 hover:text-red-300 transition-colors"
                  disabled={uploading}
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-2">
                Source System
              </label>
              <input
                type="text"
                value={sourceSystem}
                onChange={(e) => setSourceSystem(e.target.value)}
                placeholder="e.g., SAP, Oracle"
                className="w-full border border-gray-600 bg-dark text-white rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-colors placeholder-gray-400"
                disabled={uploading}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-2">
                Business Unit
              </label>
              <input
                type="text"
                value={businessUnit}
                onChange={(e) => setBusinessUnit(e.target.value)}
                placeholder="e.g., Finance, HR"
                className="w-full border border-gray-600 bg-dark text-white rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-colors placeholder-gray-400"
                disabled={uploading}
              />
            </div>
          </div>

          <Button
            onClick={handleUpload}
            disabled={!file || uploading}
            className="w-full bg-gradient-to-r from-[#3A6FC9] to-[#4D72AF] text-white hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {uploading ? (
              <>
                <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
                Uploading...
              </>
            ) : (
              'Upload File'
            )}
          </Button>
        </div>
      </div>

      {result && (
        <div className="bg-gray-800 rounded-lg border border-gray-700 p-6">
          <h3 className="text-lg font-semibold text-white mb-4">Upload Results</h3>
          <div className="space-y-2 text-sm">
            <p><span className="font-medium text-gray-300">Log ID:</span> <span className="text-white">{result.log_id}</span></p>
            <p><span className="font-medium text-gray-300">Rows Processed:</span> <span className="text-white">{result.rows_processed.toLocaleString()}</span></p>
            <p><span className="font-medium text-gray-300">Rows Inserted:</span> <span className="text-white">{result.rows_inserted.toLocaleString()}</span></p>
            <p><span className="font-medium text-gray-300">Quality Score:</span> <span className="text-white">{Math.round(result.quality_report?.overall_score * 100)}%</span></p>
            {result.anomalies && result.anomalies.length > 0 && (
              <p className="text-red-400">
                <span className="font-medium">Anomalies:</span> {result.anomalies.length} issues detected
              </p>
            )}
          </div>
          <a
            href={`/core-data/ingestion/status/${result.log_id}`}
            className="mt-4 inline-block text-[#3A6FC9] hover:text-[#2D5AA3] text-sm font-medium"
          >
            View Detailed Log →
          </a>
        </div>
      )}
    </div>
  )
}