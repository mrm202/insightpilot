'use client'

import { useState, useEffect } from 'react';
import LoadingSpinner from '@/components/ui/loading-spinner';
import { coreDataAPI } from '@/lib/api/core-data';
import { DataIngestionLog, DataSource, EntityCounts, DataQualityMetric } from '@/lib/types/core-data';
import {
	Upload, Database, RefreshCw, AlertCircle, CheckCircle, FileText, Users, FileBarChart,
	Package, Table, Layers, GitBranch, BarChart3, Zap, Cpu, Network, Eye
} from 'lucide-react'
import { Table as MainTable, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import Link from 'next/link';
import { useAuth } from '@/contexts/auth-context';
import { useRouter } from 'next/navigation';
import MultiFileUpload from '@/components/core-data/file-upload-process';

// Mock data for when APIs are not available
const mockAllTablesData = {
	tables_data: {
		customers: {
			data: [
				{ id: 1, name: "John Doe", email: "john@example.com", status: "active" },
				{ id: 2, name: "Jane Smith", email: "jane@example.com", status: "active" },
				{ id: 3, name: "Bob Johnson", email: "bob@example.com", status: "inactive" }
			],
			schema: { id: "number", name: "string", email: "string", status: "string" },
			properties: {
				column_count: 4,
				total_rows: 1500,
				last_updated: "2024-01-20T10:30:00Z"
			}
		},
		invoices: {
			data: [
				{ id: 1, customer_id: 1, amount: 1000.50, status: "paid" },
				{ id: 2, customer_id: 2, amount: 2500.75, status: "pending" },
				{ id: 3, customer_id: 1, amount: 500.25, status: "paid" }
			],
			schema: { id: "number", customer_id: "number", amount: "number", status: "string" },
			properties: {
				column_count: 4,
				total_rows: 5000,
				last_updated: "2024-01-20T09:15:00Z"
			}
		},
		inventory_items: {
			data: [
				{ id: 1, name: "Laptop", category: "Electronics", quantity: 50, price: 999.99 },
				{ id: 2, name: "Mouse", category: "Electronics", quantity: 100, price: 29.99 },
				{ id: 3, name: "Keyboard", category: "Electronics", quantity: 75, price: 79.99 }
			],
			schema: { id: "number", name: "string", category: "string", quantity: "number", price: "number" },
			properties: {
				column_count: 5,
				total_rows: 250,
				last_updated: "2024-01-19T16:45:00Z"
			}
		}
	},
	total_tables: 3,
	limit_per_table: 5
}

export default function CoreDataPage() {
	const [ingestionLogs, setIngestionLogs] = useState<DataIngestionLog[]>([])
	const [dataSources, setDataSources] = useState<DataSource[]>([])
	const [entityCounts, setEntityCounts] = useState<EntityCounts | null>(null)
	const [qualityMetrics, setQualityMetrics] = useState<DataQualityMetric | null>(null)
	const [allTablesData, setAllTablesData] = useState<any>(null)
	const [selectedTable, setSelectedTable] = useState<string | null>(null)
	const [tableData, setTableData] = useState<any>(null)
	const [loading, setLoading] = useState(true)
	const [uploading, setUploading] = useState(false)
	const [activeTab, setActiveTab] = useState('overview')
	const [apiErrors, setApiErrors] = useState<{ [key: string]: string }>({})
	const { isAuthenticated, loading: authLoading } = useAuth()
	const router = useRouter()

	useEffect(() => {
		if (!authLoading && !isAuthenticated) {
			router.push('/auth/login')
			return
		}
		if (isAuthenticated) {
			loadData()
		}
	}, [isAuthenticated, authLoading, router])

	const loadData = async () => {
		try {
			setLoading(true)
			setApiErrors({})

			const [
				logsResponse,
				sourcesResponse,
				// countsResponse, 
				// metricsResponse
			] = await Promise.all([
				coreDataAPI.getIngestionLogs().catch(e => {
					console.error('Failed to load ingestion logs:', e)
					setApiErrors(prev => ({ ...prev, ingestionLogs: 'Failed to load ingestion logs' }))
					return { logs: [] }
				}),
				coreDataAPI.getDataSources().catch(e => {
					console.error('Failed to load data sources:', e)
					setApiErrors(prev => ({ ...prev, dataSources: 'Failed to load data sources' }))
					return []
				}),
				// coreDataAPI.getEntityCounts().catch(e => {
				//   console.error('Failed to load entity counts:', e)
				//   setApiErrors(prev => ({...prev, entityCounts: 'Failed to load entity counts'}))
				//   return null
				// }),
				// coreDataAPI.getDataQualityMetrics(30).catch(e => {
				//   console.error('Failed to load quality metrics:', e)
				//   setApiErrors(prev => ({...prev, qualityMetrics: 'Failed to load quality metrics'}))
				//   return null
				// })
			])

			setIngestionLogs(logsResponse.logs || [])
			setDataSources(sourcesResponse || [])
			// setEntityCounts(countsResponse)
			// setQualityMetrics(metricsResponse)

			// Load tables data
			await loadTablesData()
		} catch (error) {
			console.error('Failed to load data:', error)
		} finally {
			setLoading(false)
		}
	}

	const loadTablesData = async () => {
		try {
			const tablesData = await coreDataAPI.getAllTablesData(5).catch(e => {
				console.warn('Using mock data for tables:', e)
				return mockAllTablesData
			})
			setAllTablesData(tablesData)
		} catch (error) {
			console.error('Failed to load tables data:', error)
			setAllTablesData(mockAllTablesData)
		}
	}

	const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
		const file = event.target.files?.[0]
		if (!file) return

		setUploading(true)
		try {
			await coreDataAPI.uploadFile(file)
			await loadData() // Refresh data
		} catch (error) {
			console.error('Upload failed:', error)
			alert('Upload failed. Please try again.')
		} finally {
			setUploading(false)
			if (event.target) {
				event.target.value = ''
			}
		}
	}

	const handleTableClick = async (tableName: string) => {
		setSelectedTable(tableName)
		// In a real implementation, you would fetch the table data here
		// For now, we'll use the mock data
		if (allTablesData?.tables_data?.[tableName]) {
			setTableData(allTablesData.tables_data[tableName])
		}
	}

	const handleBackToTables = () => {
		setSelectedTable(null)
		setTableData(null)
	}

	const getStatusIcon = (status: string) => {
		switch (status) {
			case 'completed':
				return <CheckCircle className="w-5 h-5 text-green-400" />
			case 'failed':
				return <AlertCircle className="w-5 h-5 text-red-400" />
			case 'processing':
				return <RefreshCw className="w-5 h-5 text-blue-400 animate-spin" />
			default:
				return <RefreshCw className="w-5 h-5 text-gray-400" />
		}
	}

	const formatDate = (dateString: string | undefined): string => {
		if (!dateString) return 'Never'
		try {
			return new Date(dateString).toLocaleString()
		} catch (error) {
			return 'Invalid Date'
		}
	}

	if (authLoading || loading) {
		return (
			<div className="flex justify-center py-12">
				<LoadingSpinner size="lg" />
			</div>
		)
	}

	return (
		<div className="max-w-7xl mx-auto p-6">
			<div className="mb-8">
				<h1 className="text-3xl font-bold text-gray-700">Core Data Transformation</h1>
				<p className="mt-2 text-gray-700 font-semibold">
					Ingest and unify financial data from multiple sources
				</p>
			</div>

			{/* Quick Stats */}
			<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
				<div className="bg-gray-200 rounded-xl shadow-sm border border-gray-300 p-4">
					<div className="flex items-center">
						<Database className="w-8 h-8 text-blue-400" />
						<div className="ml-4">
							<p className="text-gray-700 font-bold text-lg">Data Sources</p>
							<p className="text-2xl font-bold text-gray-700">{dataSources.length}</p>
						</div>
					</div>
				</div>

				<div className="bg-gray-200 rounded-xl shadow-sm border border-gray-300 p-4">
					<div className="flex items-center">
						<FileText className="w-8 h-8 text-green-400" />
						<div className="ml-4">
							<p className="text-lg font-bold text-gray-700">Processed Files</p>
							<p className="text-2xl font-bold text-gray-700">
								{ingestionLogs.filter(log => log.status === 'completed').length}
							</p>
						</div>
					</div>
				</div>

				<div className="bg-gray-200 rounded-xl shadow-sm border border-gray-300 p-4">
					<div className="flex items-center">
						<RefreshCw className="w-8 h-8 text-yellow-400" />
						<div className="ml-4">
							<p className="text-lg font-bold text-gray-700">Active Processes</p>
							<p className="text-2xl font-bold text-gray-700">
								{ingestionLogs.filter(log => log.status === 'processing').length}
							</p>
						</div>
					</div>
				</div>

				<div className="bg-gray-200 rounded-xl shadow-sm border border-gray-300 p-4">
					<div className="flex items-center">
						<CheckCircle className="w-8 h-8 text-purple-400" />
						<div className="ml-4">
							<p className="text-lg font-bold text-gray-700">Quality Score</p>
							<p className="text-2xl font-bold text-gray-700">
								{qualityMetrics ? Math.round(qualityMetrics.overall_quality_score * 100) : 0}%
							</p>
						</div>
					</div>
				</div>
			</div>

			{/* Entity Counts */}
			{entityCounts && (
				<div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-8">
					<div className="bg-gray-200 rounded-lg p-4 text-center">
						<Users className="w-6 h-6 text-blue-400 mx-auto mb-2" />
						<p className="text-lg font-bold text-gray-700">{entityCounts.customers}</p>
						<p className="text-xs text-gray-400">Customers</p>
					</div>
					<div className="bg-gray-200 rounded-lg p-4 text-center">
						<FileBarChart className="w-6 h-6 text-green-400 mx-auto mb-2" />
						<p className="text-lg font-bold text-gray-700">{entityCounts.invoices}</p>
						<p className="text-xs text-gray-400">Invoices</p>
					</div>
					<div className="bg-gray-200 rounded-lg p-4 text-center">
						<Package className="w-6 h-6 text-yellow-400 mx-auto mb-2" />
						<p className="text-lg font-bold text-gray-700">{entityCounts.inventory_items}</p>
						<p className="text-xs text-gray-400">Inventory</p>
					</div>
					<div className="bg-gray-200 rounded-lg p-4 text-center">
						<Users className="w-6 h-6 text-purple-400 mx-auto mb-2" />
						<p className="text-lg font-bold text-gray-700">{entityCounts.suppliers}</p>
						<p className="text-xs text-gray-400">Suppliers</p>
					</div>
					<div className="bg-gray-200 rounded-lg p-4 text-center">
						<Database className="w-6 h-6 text-red-400 mx-auto mb-2" />
						<p className="text-lg font-bold text-gray-700">{entityCounts.data_sources}</p>
						<p className="text-xs text-gray-400">Sources</p>
					</div>
				</div>
			)}

			{/* Upload Data Files - Compact Version */}
			{/* <div className="bg-gray-200 rounded-xl shadow-sm border p-6 mb-8">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-semibold text-gray-700 mb-2">Upload Data Files</h2>
            <p className="text-gray-700 text-sm">
              Supported formats: CSV, Excel, JSON, Parquet. Maximum file size: 100MB
            </p>
          </div>
          <div className="flex items-center space-x-4">
            <input
              id="file-upload"
              type="file"
              onChange={handleFileUpload}
              className="hidden"
              accept=".csv,.xlsx,.xls,.json,.parquet"
            />
            <label
              htmlFor="file-upload"
              className={`flex items-center px-4 py-2 rounded-lg font-medium bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] transition-all cursor-pointer ${uploading ? 'opacity-50' : ''}`}
            >
              <Upload className="w-4 h-4 mr-2" />
              {uploading ? 'Uploading...' : 'Upload File'}
            </label>
          </div>
        </div>
      </div> */}

			<MultiFileUpload onUploadComplete={loadData} />

			{/* Advanced Data Insights Section */}
			<div className="bg-gray-200 rounded-xl shadow-sm border p-6 mb-8">
				<div className="flex items-center justify-between mb-6">
					<h2 className="text-xl font-semibold text-gray-700">Advanced Data Insights</h2>
					<button
						onClick={loadData}
						className="flex items-center text-sm px-4 py-2 rounded-lg font-medium bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] transition-all"
					>
						<RefreshCw className="w-4 h-4 mr-2" />
						Refresh
					</button>
				</div>

				{/* Tab Navigation */}
				<div className="flex justify-between mb-6 bg-gray-300 rounded-lg p-1">
					<button
						onClick={() => setActiveTab('overview')}
						className={`flex items-center justify-center flex-1 px-4 py-2 font-semibold rounded-md transition-all ${activeTab === 'overview'
							? 'bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] shadow-lg'
							: 'text-gray-700 hover:text-gray-900'
							}`}
					>
						<BarChart3 className="w-4 h-4 mr-2" />
						Overview
					</button>
					<button
						onClick={() => setActiveTab('tables')}
						className={`flex items-center justify-center flex-1 px-4 py-2 font-semibold rounded-md transition-all ${activeTab === 'tables'
							? 'bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] shadow-lg'
							: 'text-gray-700 hover:text-gray-900'
							}`}
					>
						<Table className="w-4 h-4 mr-2" />
						All Tables
					</button>
					{/* <button
            onClick={() => setActiveTab('quality')}
            className={`flex items-center justify-center flex-1 px-4 py-2 font-semibold rounded-md transition-all ${
              activeTab === 'quality' 
                ? 'bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] shadow-lg'
                : 'text-gray-700 hover:text-gray-900'
            }`}
          >
            <CheckCircle className="w-4 h-4 mr-2" />
            Data Quality
          </button> */}
					<button
						onClick={() => setActiveTab('sources')}
						className={`flex items-center justify-center flex-1 px-4 py-2 font-semibold rounded-md transition-all ${activeTab === 'sources'
							? 'bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] shadow-lg'
							: 'text-gray-700 hover:text-gray-900'
							}`}
					>
						<Database className="w-4 h-4 mr-2" />
						Data Sources
					</button>
					<button
						onClick={() => setActiveTab('ingestion')}
						className={`flex items-center justify-center flex-1 px-4 py-2 font-semibold rounded-md transition-all ${activeTab === 'ingestion'
							? 'bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] shadow-lg'
							: 'text-gray-700 hover:text-gray-900'
							}`}
					>
						<FileText className="w-4 h-4 mr-2" />
						Ingestion Logs
					</button>
				</div>

				{/* Tab Content */}
				<div className="min-h-[400px]">
					{/* Overview Tab */}
					{activeTab === 'overview' && (
						<div className="space-y-6">
							{/* Data Quality Overview */}
							{qualityMetrics && (
								<div className="bg-gray-300 rounded-lg p-6">
									<h3 className="text-lg font-semibold text-gray-700 mb-4">Data Quality Overview</h3>
									<div className="grid grid-cols-2 md:grid-cols-4 gap-4">
										<div className="bg-gray-400 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-black">
												{Math.round(qualityMetrics.overall_quality_score * 100)}%
											</p>
											<p className="text-sm text-gray-800">Overall Quality</p>
										</div>
										<div className="bg-gray-400 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-black">
												{Math.round((qualityMetrics.completeness_score || 0) * 100)}%
											</p>
											<p className="text-sm text-gray-800">Completeness</p>
										</div>
										<div className="bg-gray-400 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-black">
												{Math.round((qualityMetrics.accuracy_score || 0) * 100)}%
											</p>
											<p className="text-sm text-gray-800">Accuracy</p>
										</div>
										<div className="bg-gray-400 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-black">
												{Math.round((qualityMetrics.consistency_score || 0) * 100)}%
											</p>
											<p className="text-sm text-gray-800">Consistency</p>
										</div>
									</div>
								</div>
							)}

							{/* Data Sources Summary */}
							<div className="bg-gray-300 rounded-lg p-6">
								<h3 className="text-lg font-semibold text-gray-700 mb-4">Data Sources</h3>
								<div className="space-y-3">
									{dataSources.slice(0, 3).map((source) => (
										<div key={source.id} className="flex items-center justify-between p-3 bg-gray-400 rounded-lg">
											<div className="flex items-center">
												<Database className="w-5 h-5 text-blue-400 mr-3" />
												<div>
													<p className="font-medium text-black">{source.name}</p>
													<p className="text-sm text-gray-800">{source.source_type}</p>
												</div>
											</div>
											<div className="flex items-center space-x-2">
												<span className={`px-2 py-1 rounded-full text-xs font-medium ${source.is_active
													? 'bg-green-900 text-green-300'
													: 'bg-red-900 text-red-300'
													}`}>
													{source.is_active ? 'Active' : 'Inactive'}
												</span>
											</div>
										</div>
									))}
									{dataSources.length > 3 && (
										<div className="text-center pt-2">
											<Link href="/core-data/data-sources" className="text-sm text-blue-400 hover:text-blue-300">
												View all {dataSources.length} data sources →
											</Link>
										</div>
									)}
								</div>
							</div>

							{/* Recent Ingestion Logs */}
							<div className="p-6">
								<h3 className="text-lg font-semibold text-gray-700 mb-4">Recent Ingestion Logs</h3>
								<div className="space-y-1">
									{ingestionLogs.slice(0, 3).map((log) => (
										<div key={log.id} className="flex items-center justify-between p-2 bg-gray-300 rounded-lg">
											<div className="flex items-center">
												{getStatusIcon(log.status)}
												<div className="ml-3">
													<p className="font-medium text-black">{log.file_name}</p>
													{/* <p className="text-sm text-gray-800">
                            {formatDate(log.created_at)} • {log.source_system || 'Unknown'}
                          </p> */}
												</div>
											</div>
											<div className="flex items-center space-x-2">
												<span className={`font-semibold text-sm rounded-md p-2 ${log.status === 'completed' ? 'bg-green-600' :
													log.status === 'failed' ? 'bg-red-600' :
														'bg-yellow-500'
													}`}>
													{log.status}
												</span>
											</div>
										</div>
									))}
									{ingestionLogs.length > 3 && (
										<div className="text-center pt-2">
											<Link href="/core-data/ingestion" className="text-sm text-blue-500 hover:text-blue-700">
												View all {ingestionLogs.length} ingestion logs →
											</Link>
										</div>
									)}
								</div>
							</div>
						</div>
					)}

					{/* All Tables Tab */}
					{activeTab === 'tables' && (
						<div>
							{!selectedTable ? (
								<>
									<h3 className="text-lg font-semibold text-gray-700 mb-4">All Tables</h3>
									{allTablesData?.tables_data && Object.keys(allTablesData.tables_data).length > 0
										? (
											<div className="overflow-x-auto">
												<MainTable>
													<TableHeader>
														<TableRow>
															<TableHead>Table Name</TableHead>
															<TableHead>Columns</TableHead>
															<TableHead>Total Rows</TableHead>
															<TableHead>Last Updated</TableHead>
															<TableHead className="text-center">Actions</TableHead>
														</TableRow>
													</TableHeader>
													<TableBody>
														{Object.entries(allTablesData.tables_data).map(([tableName, tableData]: [string, any]) => (
															<TableRow key={tableName} className="hover:bg-gray-50">
																<TableCell className="font-medium capitalize">
																	{tableName.replace(/_/g, ' ')}
																</TableCell>
																<TableCell>
																	{tableData.properties?.column_count || 'N/A'}
																</TableCell>
																<TableCell>
																	{tableData.properties?.total_rows?.toLocaleString() || 'N/A'}
																</TableCell>
																<TableCell>
																	{formatDate(tableData.properties?.last_updated)}
																</TableCell>
																<TableCell className="text-center">
																	<button
																		onClick={() => handleTableClick(tableName)}
																		className="inline-flex items-center gap-2 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-md transition-colors"
																	>
																		<Eye className="w-4 h-4" />
																		View Details
																	</button>
																</TableCell>
															</TableRow>
														))}
													</TableBody>
												</MainTable>
											</div>
										) : (
											<div className="text-center py-8">
												<Table className="w-12 h-12 text-gray-400 mx-auto mb-4" />
												<p className="text-gray-400">No table data available</p>
											</div>
										)
									}
								</>
							) : (
								<div>
									<div className="flex items-center justify-between mb-4">
										<div className="flex items-center">
											<button
												onClick={handleBackToTables}
												className="mr-3 text-gray-800 font-bold hover:text-black transition-colors"
											>
												← Back to Tables
											</button>
											<h3 className="text-lg font-semibold text-gray-700 capitalize">
												{selectedTable.replace(/_/g, ' ')} Data
											</h3>
										</div>
										<span className="text-sm text-gray-700">
											{tableData?.data?.length || 0} records shown
										</span>
									</div>

									{tableData?.data && tableData.data.length > 0 ? (
										<div className="overflow-x-auto">
											<MainTable className="min-w-full bg-gray-400 rounded-lg">
												<TableHeader>
													<TableRow className="border-b border-gray-600">
														{Object.keys(tableData.data[0]).map((key) => (
															<TableHead
																key={key}
																className="text-left py-3 px-4 text-sm font-medium text-gray-700 uppercase"
															>
																{key}
															</TableHead>
														))}
													</TableRow>
												</TableHeader>

												<TableBody>
													{tableData.data.map((row: any, index: number) => (
														<TableRow
															key={index}
															className="border-b border-gray-600 last:border-0 hover:bg-gray-300"
														>
															{Object.values(row).map((value: any, cellIndex) => (
																<TableCell
																	key={cellIndex}
																	className="py-3 px-4 text-sm text-gray-800 truncate max-w-xs text-center"
																>
																	{typeof value === 'object'
																		? JSON.stringify(value)
																		: String(value)
																	}
																</TableCell>
															))}
														</TableRow>
													))}
												</TableBody>
											</MainTable>
										</div>
									) : (
										<div className="text-center py-8 bg-gray-700 rounded-lg">
											<Table className="w-12 h-12 text-gray-400 mx-auto mb-4" />
											<p className="text-gray-400">No data available for this table</p>
										</div>
									)}
								</div>
							)}
						</div>
					)}

					{/* Data Quality Tab */}
					{activeTab === 'quality' && (
						<div>
							<h3 className="text-lg font-semibold text-gray-700 mb-4">Data Quality Details</h3>
							{qualityMetrics ? (
								<div className="space-y-6">
									<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
										<div className="bg-gray-700 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-gray-700">
												{Math.round(qualityMetrics.overall_quality_score * 100)}%
											</p>
											<p className="text-sm text-gray-400">Overall Score</p>
										</div>
										<div className="bg-gray-700 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-white">
												{Math.round((qualityMetrics.completeness_score || 0) * 100)}%
											</p>
											<p className="text-sm text-gray-400">Completeness</p>
										</div>
										<div className="bg-gray-700 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-white">
												{Math.round((qualityMetrics.accuracy_score || 0) * 100)}%
											</p>
											<p className="text-sm text-gray-400">Accuracy</p>
										</div>
										<div className="bg-gray-700 rounded-lg p-4 text-center">
											<p className="text-2xl font-bold text-white">
												{qualityMetrics.anomaly_count || 0}
											</p>
											<p className="text-sm text-gray-400">Anomalies</p>
										</div>
									</div>

									{qualityMetrics.recommendations && qualityMetrics.recommendations.length > 0 && (
										<div className="bg-gray-700 rounded-lg p-4">
											<h4 className="font-medium text-white mb-3">Recommendations</h4>
											<ul className="space-y-2">
												{qualityMetrics.recommendations.map((rec: string, index: number) => (
													<li key={index} className="flex items-start text-sm text-gray-300">
														<CheckCircle className="w-4 h-4 text-green-400 mr-2 mt-0.5 flex-shrink-0" />
														{rec}
													</li>
												))}
											</ul>
										</div>
									)}
								</div>
							) : (
								<div className="text-center py-8">
									<CheckCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
									<p className="text-gray-400">No quality metrics available</p>
								</div>
							)}
						</div>
					)}

					{/* Data Sources Tab */}
					{activeTab === 'sources' && (
						<div>
							<h3 className="text-lg font-semibold text-gray-700 mb-4">Data Sources</h3>
							<div className="space-y-4">
								{dataSources.map((source) => (
									<div key={source.id} className="flex items-center justify-between p-4 bg-gray-700 rounded-lg">
										<div className="flex items-center">
											<Database className="w-5 h-5 text-blue-400 mr-3" />
											<div>
												<p className="font-medium text-white">{source.name}</p>
												<p className="text-sm text-gray-400">{source.source_type}</p>
												{source.last_sync && (
													<p className="text-xs text-gray-500">
														Last sync: {formatDate(source.last_sync)}
													</p>
												)}
											</div>
										</div>
										<div className="flex items-center space-x-4">
											<span className={`px-2 py-1 rounded-full text-xs font-medium ${source.is_active
												? 'bg-green-900 text-green-300'
												: 'bg-red-900 text-red-300'
												}`}>
												{source.is_active ? 'Active' : 'Inactive'}
											</span>
											<button className="text-blue-400 hover:text-blue-300 text-sm font-medium">
												Sync
											</button>
										</div>
									</div>
								))}
							</div>
						</div>
					)}

					{/* Ingestion Logs Tab */}
					{activeTab === 'ingestion' && (
						<div>
							<h3 className="text-lg font-semibold text-gray-700 mb-4">Recent Ingestion Logs</h3>
							<div className="space-y-3">
								{ingestionLogs.map((log) => (
									<div key={log.id} className="flex items-center justify-between p-4 bg-gray-700 rounded-lg">
										<div className="flex items-center">
											{getStatusIcon(log.status)}
											<div className="ml-3">
												<p className="font-medium text-white">{log.file_name}</p>
												{/* <p className="text-sm text-gray-400">
                          {formatDate(log.created_at)} • {log.source_system || 'Unknown'} • 
                          {(log.rows_processed || log.records_processed || 0).toLocaleString()} records
                        </p> */}
											</div>
										</div>
										<div className="flex items-center space-x-4">
											<span className={`text-sm font-medium ${log.status === 'completed' ? 'text-green-400' :
												log.status === 'failed' ? 'text-red-400' :
													'text-yellow-400'
												}`}>
												{log.status}
											</span>
										</div>
									</div>
								))}
							</div>
						</div>
					)}
				</div>
			</div>
		</div>
	)
}