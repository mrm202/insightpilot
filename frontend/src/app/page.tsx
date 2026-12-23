'use client'

import { useState, useEffect } from 'react';
// import { DataIngestionLog, DataSource, EntityCounts, DataQualityMetric } from '@/lib/types/core-data';
import {
	Sparkles, FileText, Database, LayoutDashboard, TrendingUp, ArrowRight, Clock
} from 'lucide-react';
import { Button } from '@/components/ui/home-button';
import { Card } from '@/components/ui/card';
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'

interface Message {
	id: string
	type: 'user' | 'assistant'
	content: string
	timestamp: Date
	data?: any
	chart?: any
}

export default function HomePage() {
	// const [ingestionLogs, setIngestionLogs] = useState<DataIngestionLog[]>([])
	// const [dataSources, setDataSources] = useState<DataSource[]>([])
	// const [entityCounts, setEntityCounts] = useState<EntityCounts | null>(null)
	// const [qualityMetrics, setQualityMetrics] = useState<DataQualityMetric | null>(null)
	const [loading, setLoading] = useState(true)

	const { isAuthenticated, loading: authLoading } = useAuth()
	const router = useRouter()

	const onMenuClick = (menu: string) => {
		router.push(menu);
	};

	const quickActions = [
		{
			icon: FileText,
			label: 'Generate Report',
			description: 'Create custom financial reports',
			gradient: 'from-[#5b9fe3] to-[#4a8ed2]',
			onClick: () => onMenuClick('reports')
		},
		{
			icon: Database,
			label: 'Connect Data Source',
			description: 'Integrate new data sources',
			gradient: 'from-[#6abb49] to-[#5aa939]',
			onClick: () => onMenuClick('core-data')
		},
		{
			icon: LayoutDashboard,
			label: 'Create Dashboard',
			description: 'Build custom dashboard view',
			gradient: 'from-purple-600 to-purple-800',
			onClick: () => onMenuClick('dashboards')
		},
		{
			icon: TrendingUp,
			label: 'Analyze Trends',
			description: 'View predictive analytics',
			gradient: 'from-[#063232] to-[#0a4a4a]',
			onClick: () => onMenuClick('dashboards')
		},
	];

	const recentActivities = [
		{
			type: 'report',
			title: 'Q4 Financial Report',
			description: 'Generated monthly revenue report',
			time: '2 hours ago',
			icon: FileText,
			color: 'text-[#5b9fe3]',
			bgColor: 'bg-blue-50',
			linkTo: 'Reports'
		},
		{
			type: 'data',
			title: 'Data Source Updated',
			description: 'ERP system sync completed',
			time: '5 hours ago',
			icon: Database,
			color: 'text-[#6abb49]',
			bgColor: 'bg-green-50',
			linkTo: 'Data sources'
		},
		{
			type: 'dashboard',
			title: 'Sales Dashboard Modified',
			description: 'Added new KPI metrics',
			time: '1 day ago',
			icon: LayoutDashboard,
			color: 'text-purple-600',
			bgColor: 'bg-purple-50',
			linkTo: 'Dashboard'
		},
		{
			type: 'analysis',
			title: 'Trend Analysis Complete',
			description: 'Revenue forecast updated',
			time: '2 days ago',
			icon: TrendingUp,
			color: 'text-amber-600',
			bgColor: 'bg-amber-50',
			linkTo: 'Dashboard'
		},
	];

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
			// const [logsResponse, sourcesResponse, countsResponse, metricsResponse] =
			//   await Promise.all([
			//     coreDataAPI.getIngestionLogs(),
			//     coreDataAPI.getDataSources(),
			//     coreDataAPI.getEntityCounts(),
			//     coreDataAPI.getDataQualityMetrics(30),
			//   ])
			// setIngestionLogs(logsResponse.logs || [])
			// setDataSources(sourcesResponse || [])
			// setEntityCounts(countsResponse)
			// setQualityMetrics(metricsResponse)
		} catch (error) {
			console.error('Failed to load data:', error)
		} finally {
			setLoading(false)
		}
	}

	// const getStatusIcon = (status: string) => {
	//   switch (status) {
	//     case 'completed':
	//       return <CheckCircle className="w-5 h-5 text-green-400" />
	//     case 'failed':
	//       return <AlertCircle className="w-5 h-5 text-red-400" />
	//     case 'processing':
	//       return <RefreshCw className="w-5 h-5 text-blue-400 animate-spin" />
	//     default:
	//       return <RefreshCw className="w-5 h-5 text-gray-400" />
	//   }
	// }

	// const getStatusColor = (status: string) => {
	//   switch (status) {
	//     case 'completed':
	//       return 'text-green-400'
	//     case 'failed':
	//       return 'text-red-400'
	//     case 'processing':
	//       return 'text-yellow-400'
	//     default:
	//       return 'text-gray-400'
	//   }
	// }

	if (authLoading || loading) {
		return (
			<div className="flex items-center justify-center min-h-[calc(100vh-80px)]">
				<div className="animate-spin rounded-full h-12 w-12 border-b-2 border-[#3A6FC9]"></div>
			</div>
		)
	}

	return (
		<div className="space-y-8 max-w-7xl mx-auto p-6">

			{/* Ask Neo CTA Card */}
			<div className="bg-gradient-to-br from-[#063232] via-[#0a4a4a] to-[#2d5a7b] rounded-2xl p-8 text-white relative overflow-hidden">

				<div className="relative z-10">
					<div className="flex items-center gap-4 mb-6 justify-center">
						<div className="w-16 h-16 bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] rounded-2xl flex items-center justify-center">
							<Sparkles className="w-8 h-8 text-white" />
						</div>
						<div>
							<h2 className="text-white text-2xl font-medium">Ask Neo</h2>
							<p className="text-gray-300 text-[16px] font-medium">Your AI-powered financial assistant</p>
						</div>
					</div>

					{/* Welcome Message */}
					<div className="text-center text-white bg-gray-600 bg-opacity-20 rounded-lg p-6 my-6">
						<p className="text-lg font-medium">Hello! I'm Neo, your intelligent financial assistant.</p>
						<p>I can help you analyze data, generate reports, forecast trends, and answer any questions about your financial metrics.</p>
					</div>

					<div className="flex justify-center">
						<Button
							onClick={() => onMenuClick('ask-neo')}
							className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] text-white text-xl font-medium hover:from-[#4a8ed2] hover:to-[#5aa939] w-[250px] h-[60px]"
						>
							Chat with Neo
							<ArrowRight className="w-4 h-4 ml-2" />
						</Button>
					</div>
				</div>
			</div>

			{/* Quick Actions Grid */}
			<div>
				<h3 className="text-gray-700 text-xl font-semibold mb-4">Quick Actions</h3>
				<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
					{quickActions.map((action, index) => (
						<button
							key={index}
							onClick={action.onClick}
							className={`bg-gradient-to-br ${action.gradient} p-6 rounded-2xl text-white text-left transform hover:scale-105 transition-all hover:shadow-xl group`}
						>
							<div className="w-12 h-12 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center mb-4">
								<action.icon className="w-6 h-6 text-white" />
							</div>
							<h4 className="text-white mb-2">{action.label}</h4>
							<p className="text-white/80">{action.description}</p>
							<div className="mt-4 flex items-center gap-2 text-white/90 group-hover:gap-3 transition-all">
								<span>Get Started</span>
								<ArrowRight className="w-4 h-4" />
							</div>
						</button>
					))}
				</div>
			</div>

			{/* Recent Activity */}
			<div>
				<div className="flex items-center justify-between mb-4">
					<h3 className="text-gray-700 text-xl font-semibold mb-4">Recent Activity</h3>
					<Button variant="ghost" size="sm">
						View All
					</Button>
				</div>
				<Card className="divide-y divide-gray-100 bg-white">
					{recentActivities.map((activity, index) => (
						<div
							key={index}
							className="p-6 hover:bg-gray-50 transition-colors cursor-pointer group"
							onClick={() => onMenuClick(activity.linkTo)}
						>
							<div className="flex items-start gap-4">
								<div className={`w-12 h-12 ${activity.bgColor} rounded-xl flex items-center justify-center flex-shrink-0`}>
									<activity.icon className={`w-6 h-6 ${activity.color}`} />
								</div>
								<div className="flex-1 min-w-0">
									<div className="flex items-start justify-between gap-4">
										<div className="flex-1">
											<h4 className="text-gray-900 mb-1 group-hover:text-[#5b9fe3] transition-colors">
												{activity.title}
											</h4>
											<p className="text-gray-600">{activity.description}</p>
										</div>
										<div className="flex items-center gap-2 text-gray-500 flex-shrink-0">
											<Clock className="w-4 h-4" />
											<span>{activity.time}</span>
										</div>
									</div>
									<Button
										variant="ghost"
										size="sm"
										className="mt-3 text-[#5b9fe3] hover:text-[#4a8ed2] opacity-0 group-hover:opacity-100 transition-opacity"
									>
										Go to {activity.linkTo}
										<ArrowRight className="w-4 h-4 ml-2" />
									</Button>
								</div>
							</div>
						</div>
					))}
				</Card>
			</div>

			{/* Stats Overview */}
			<div className="grid grid-cols-1 md:grid-cols-3 gap-6">
				<Card className="p-6 bg-gradient-to-br from-blue-50 to-white border-l-4 border-[#5b9fe3]">
					<div className="flex items-center justify-between mb-4">
						<h4 className="text-gray-900">Active Dashboards</h4>
						<LayoutDashboard className="w-5 h-5 text-[#5b9fe3]" />
					</div>
					<p className="text-gray-900 text-3xl mb-2">4</p>
					<p className="text-gray-600">2 updated today</p>
				</Card>

				<Card className="p-6 bg-gradient-to-br from-green-50 to-white border-l-4 border-[#6abb49]">
					<div className="flex items-center justify-between mb-4">
						<h4 className="text-gray-900">Data Sources</h4>
						<Database className="w-5 h-5 text-[#6abb49]" />
					</div>
					<p className="text-gray-900 text-3xl mb-2">7</p>
					<p className="text-gray-600">All synced</p>
				</Card>

				<Card className="p-6 bg-gradient-to-br from-purple-50 to-white border-l-4 border-purple-600">
					<div className="flex items-center justify-between mb-4">
						<h4 className="text-gray-900">Reports Generated</h4>
						<FileText className="w-5 h-5 text-purple-600" />
					</div>
					<p className="text-gray-900 text-3xl mb-2">23</p>
					<p className="text-gray-600">This month</p>
				</Card>
			</div>

		</div>
	)
}