'use client'

import { useState, useEffect } from 'react';
import { coreDataAPI } from '@/lib/api/core-data';
import { DataIngestionLog } from '@/lib/types/core-data';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import LoadingSpinner from '@/components/ui/loading-spinner';
import { Badge } from '@/components/ui/badge';
import { RefreshCw, FileText, Clock, CheckCircle, XCircle, ArrowLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
	Select,
	SelectContent,
	SelectItem,
	SelectTrigger,
	SelectValue,
} from '@/components/ui/select';
import { useAuth } from '@/contexts/auth-context';
import { useRouter } from 'next/navigation';

const statusIcons = {
	pending: Clock,
	processing: RefreshCw,
	completed: CheckCircle,
	failed: XCircle
}

export default function IngestionPage() {
	const [logs, setLogs] = useState<DataIngestionLog[]>([])
	const [loading, setLoading] = useState(true)
	const [filter, setFilter] = useState({ status: 'all', search: '' })
	const { isAuthenticated, loading: authLoading } = useAuth()
	const router = useRouter()

	useEffect(() => {
		if (!authLoading && !isAuthenticated) {
			router.push('/auth/login')
			return
		}
		if (isAuthenticated) {
			fetchLogs()
		}
	}, [filter.status, isAuthenticated, authLoading, router])

	const fetchLogs = async () => {
		setLoading(true)
		try {
			const data = await coreDataAPI.getIngestionLogs(0, 50, filter.status === 'all' ? undefined : filter.status)
			setLogs(data.logs || [])
		} catch (error) {
			console.error('Failed to fetch logs:', error)
		} finally {
			setLoading(false)
		}
	}

	const filteredLogs = logs.filter(log =>
		log.file_name.toLowerCase().includes(filter.search.toLowerCase())
	)

	const StatusIcon = ({ status }: { status: string }) => {
		const IconComponent = statusIcons[status as keyof typeof statusIcons] || Clock
		return <IconComponent className="h-4 w-4" />
	}

	const formatDate = (dateString: string | undefined): string => {
		if (!dateString) return 'N/A'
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

			<div className="flex items-center justify-between mb-6">
				<Button
					variant="ghost"
					size="sm"
					onClick={() => router.back()}
					className="h-9 min-w-9 mx-4"
				>
					<ArrowLeft className="w-4 h-4 text-black hover:text-white" />
				</Button>
				<div className='w-full'>
					<h1 className="text-3xl font-bold text-gray-700">Data Ingestion Logs</h1>
					<p className="mt-2 text-gray-700 font-semibold">
						Monitor and track data ingestion processes
					</p>
				</div>
				<Button onClick={fetchLogs} className="flex items-center text-sm px-4 py-2 rounded-lg font-medium bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] transition-all">
					<RefreshCw className="h-4 w-4 mr-2" />
					Refresh
				</Button>
			</div>

			<Card className="bg-gray-200 rounded-xl shadow-sm border">

				<CardHeader className="flex flex-row items-center justify-between">
					<CardTitle className='text-gray-800'>Recent Uploads</CardTitle>
					<div className="flex items-center space-x-4">
						<Input
							placeholder="Search files..."
							value={filter.search}
							onChange={(e) => setFilter(prev => ({ ...prev, search: e.target.value }))}
							className="w-64"
							name={'search'}
						/>
						<Select
							value={filter.status}
							onValueChange={(value) => setFilter(prev => ({ ...prev, status: value }))}
						>
							<SelectTrigger className="w-[180px] border-gray-600">
								<SelectValue placeholder="All Statuses" />
							</SelectTrigger>
							<SelectContent className="border-gray-600">
								<SelectItem value="all">All Statuses</SelectItem>
								<SelectItem value="pending">Pending</SelectItem>
								<SelectItem value="processing">Processing</SelectItem>
								<SelectItem value="completed">Completed</SelectItem>
								<SelectItem value="failed">Failed</SelectItem>
							</SelectContent>
						</Select>
					</div>
				</CardHeader>

				<CardContent>
					<Table>
						<TableHeader>
							<TableRow className="border-gray-700">
								<TableHead>File Name</TableHead>
								<TableHead>Status</TableHead>
								<TableHead>Rows Processed</TableHead>
								<TableHead>Quality Score</TableHead>
								<TableHead>Started</TableHead>
								<TableHead>Actions</TableHead>
							</TableRow>
						</TableHeader>
						<TableBody>
							{filteredLogs.map((log) => (
								<TableRow key={log.id || log.log_id} className="border-gray-700">
									<TableCell className="font-medium">
										<div className="flex items-center">
											<FileText className="h-4 w-4 mr-2 text-gray-800" />
											{log.file_name}
										</div>
									</TableCell>
									<TableCell>
										<Badge variant={
											log.status === 'completed' ? 'default' :
												log.status === 'failed' ? 'destructive' : 'secondary'
										}>
											<div className="flex items-center py-1">
												<StatusIcon status={log.status} />
												<span className="ml-1 capitalize">{log.status}</span>
											</div>
										</Badge>
									</TableCell>
									<TableCell className='text-center'>{(log.rows_processed || log.records_processed || 0).toLocaleString()}</TableCell>
									<TableCell className='text-center'>
										{log.quality_score ? (
											<span className="text-green-600 font-medium">{Math.round(log.quality_score * 100)}%</span>
										) : (
											<span className="text-gray-600">N/A</span>
										)}
									</TableCell>
									<TableCell>
										{formatDate(log.started_at)}
									</TableCell>
									<TableCell>
										<Button
											variant="outline"
											size="sm"
											className="flex items-center text-sm px-4 py-2 rounded-lg font-medium bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white hover:from-[#4a8ed2] hover:to-[#5aa939] transition-all"
											onClick={() => router.push(`/core-data/ingestion/status/${log.log_id || log.id}`)}
										>
											View Details
										</Button>
									</TableCell>
								</TableRow>
							))}
						</TableBody>
					</Table>
					{filteredLogs.length === 0 && (
						<div className="text-center py-8 text-gray-700">
							No ingestion logs found.
						</div>
					)}
				</CardContent>
			</Card>
		</div>
	)
}