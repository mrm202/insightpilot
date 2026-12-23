'use client'

import { useState, useEffect, useRef } from 'react'
import { dashboardAPI } from '@/lib/api/dashboards'
import {
	Plus, Grid, Search, Brain, AlertCircle, LayoutDashboard, RefreshCw,
	LayoutGrid, List, Calendar, Star, Bell, Filter, X, BarChart3,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
	Card, CardContent
} from '@/components/ui/card';
import {
	Input
} from '@/components/ui/input';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import LoadingSpinner from '@/components/ui/loading-spinner';
import Link from 'next/link';
import { useAuth } from '@/contexts/auth-context';
import { useNotification } from '@/contexts/notification-context';
import { useTimeAgo } from '@/lib/hooks/useTimeAgo';


export default function DashboardsPage() {
	const [dashboards, setDashboards] = useState<any[]>([])
	const [loading, setLoading] = useState(true)
	const [error, setError] = useState<string>('')

	const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
	// const [views, setViews] = useState<View[]>(mockViews);
	const [searchTerm, setSearchTerm] = useState('');
	const getTimeAgo = useTimeAgo();

	// const togglePin = (viewId: string, e: React.MouseEvent) => {
	// 	e.stopPropagation();
	// 	setViews(views.map(view =>
	// 		view.id === viewId ? { ...view, isPinned: !view.isPinned } : view
	// 	));
	// };

	// const dismissUpdate = (viewId: string, e: React.MouseEvent) => {
	// 	e.stopPropagation();
	// 	setViews(views.map(view =>
	// 		view.id === viewId ? { ...view, hasUpdate: false } : view
	// 	));
	// };

	// const filteredViews = views.filter(view =>
	// 	view.name.toLowerCase().includes(searchTerm.toLowerCase())
	// );

	const { isAuthenticated, loading: authLoading, user, checkAuth } = useAuth()
	const { addNotification } = useNotification()

	// Track whether the initial load has already been triggered by the auth effect,
	// so the debounce effect doesn't fire a duplicate fetch on first mount.
	const initialLoadDone = useRef(false)

	useEffect(() => {
		const initializeAuth = async () => {
			if (!authLoading && !isAuthenticated) {

				const hasValidToken = await checkAuth()
				if (!hasValidToken) {
					window.location.href = '/auth/login'
					return
				}
			}

			if (isAuthenticated ||
				authLoading === false) {
				initialLoadDone.current = true
				fetchDashboards()
			}
		}

		initializeAuth()
	}, [isAuthenticated, authLoading, checkAuth])

	// Debounced search: re-fetch 400ms after the user stops typing.
	// Skip the very first run (mount) because the auth effect already triggers the initial fetch.
	useEffect(() => {
		if (!initialLoadDone.current) return
		const timer = setTimeout(() => {
			if (!authLoading && isAuthenticated) {
				fetchDashboards()
			}
		}, 400)
		return () => clearTimeout(timer)
	}, [searchTerm])

	const fetchDashboards = async () => {
		setLoading(true)
		setError('')
		try {
			const data = await dashboardAPI.getDashboards(0, 20, searchTerm)
			setDashboards(data.dashboards || [])
		} catch (error: any) {
			setError(error.message || 'Failed to load dashboards')
			setDashboards([])

		} finally {
			setLoading(false)
		}
	}

	const handleDeleteDashboard = async (dashboardId: number, dashboardName: string) => {
		if (!confirm(`Are you sure you want to delete "${dashboardName}"? This action cannot be undone.`)) return
		try {
			await dashboardAPI.deleteDashboard(dashboardId)
			addNotification({
				type: 'success',
				title: 'Dashboard Deleted',
				message: `"${dashboardName}" has been deleted`
			})
			fetchDashboards()
		} catch (error: any) {
			addNotification({
				type: 'error',
				title: 'Error',
				message: error.message ||
					'Failed to delete dashboard'
			})
		}
	}

	const handleRefresh = () => {
		fetchDashboards()
	}

	const handleRetryAuth = async () => {

		const hasValidToken = await checkAuth()
		if (hasValidToken) {
			fetchDashboards()
		} else {
			window.location.href = '/auth/login'
		}
	}

	if (authLoading) {
		return (
			<div className="flex items-center justify-center min-h-[calc(100vh-80px)]">
				<LoadingSpinner size="lg" />
			</div>
		)
	}

	return (
		<div className="max-w-7xl mx-auto p-6 flex flex-col gap-6">

			{/* Heading and navigation buttons */}
			<div className="flex items-center justify-between">
				<div>
					<h2 className="text-gray-600 text-2xl font-bold">My Dashboards</h2>
					<p className="text-gray-600 mt-1 font-semibold">Create and manage your custom dashboards</p>
				</div>
				<div className="flex items-center gap-2">
					<Link href="/dashboards/recommendations">
						<Button className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] w-[140px] text-gray-100 font-semibold">
							<Plus className="w-4 h-4 mr-2" />
							Create New
						</Button>
					</Link>
					<Button onClick={handleRefresh} className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] w-[140px] text-gray-100 font-semibold">
						<RefreshCw className="w-4 h-4 mr-2" />
						Refresh
					</Button>
				</div>
			</div>

			{error && (
				<div className="bg-red-900/50 border border-red-700 rounded-lg p-4">
					<div className="flex items-center">
						<AlertCircle className="h-5 w-5 text-red-400 mr-3" />
						<div>

							<h3 className="text-red-200 font-medium">Error</h3>
							<p className="text-red-200 text-sm mt-1">{error}</p>
							<Button
								onClick={handleRetryAuth}
								className="mt-2 bg-red-600 hover:bg-red-700 text-white text-sm"
							>
								Retry
							</Button>
						</div>
					</div>
				</div>
			)}

			{/* Search and Filter Bar */}
			<div className="bg-gradient-to-br from-[#063232] via-[#0a4a4a] to-[#2d5a7b] rounded-2xl p-4 relative overflow-hidden">
				<div className="flex items-center justify-between gap-4">
					{/* Left side - Metrics */}
					<div className="flex items-center gap-4">
						<TooltipProvider>
							<Tooltip>
								<TooltipTrigger asChild>
									<div className="flex items-center justify-center gap-4 w-22 px-4 py-1 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
										<LayoutDashboard className="w-5 h-5 text-gray-300" />
										<div className="text-white text-xl">{dashboards.length}</div>
									</div>
								</TooltipTrigger>
								<TooltipContent>
									<p>Dashboards</p>
								</TooltipContent>
							</Tooltip>
						</TooltipProvider>

						<TooltipProvider>
							<Tooltip>
								<TooltipTrigger asChild>
									<div className="flex items-center justify-center gap-4 w-22 px-4 py-1 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
										<Star className="w-5 h-5 text-yellow-300" />
										<div className="text-white text-xl">5</div>
									</div>
								</TooltipTrigger>
								<TooltipContent>
									<p>Pinned</p>
								</TooltipContent>
							</Tooltip>
						</TooltipProvider>

						<TooltipProvider>
							<Tooltip>
								<TooltipTrigger asChild>
									<div className="flex items-center justify-center gap-4 w-22 px-4 py-1 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
										<Bell className="w-5 h-5 text-red-300" />
										<div className="text-white text-xl">3</div>
									</div>
								</TooltipTrigger>
								<TooltipContent>
									<p>Updates</p>
								</TooltipContent>
							</Tooltip>
						</TooltipProvider>
					</div>

					{/* Right side - Search and Controls */}
					<div className="flex items-center gap-2 flex-1 justify-end">
						<div className={`relative transition-all duration-300 ${searchTerm ? 'w-80' : 'w-56'}`}>
							<Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
							<Input
								type="text"
								placeholder="Search dashboards..."
								value={searchTerm}
								onChange={(e) => setSearchTerm(e.target.value)}
								className={`pl-10 !bg-white border-gray-300 text-gray-900 placeholder:text-gray-500 focus:!bg-white ${searchTerm ? 'pr-10' : ''}`}
							/>
							{searchTerm && (
								<button
									onClick={() => setSearchTerm('')}
									className="absolute right-3 top-1/2 transform -translate-y-1/2 p-1 hover:bg-gray-100 rounded transition-colors"
								>
									<X className="w-4 h-4 text-gray-500" />
								</button>
							)}
						</div>
						<TooltipProvider>
							<Tooltip>
								<TooltipTrigger asChild>
									<Button variant="outline" size="sm" className="bg-white/10 border-white/20 text-white hover:bg-white/20">
										<Filter className="w-4 h-4" />
									</Button>
								</TooltipTrigger>
								<TooltipContent>
									<p>Filter Dashboards</p>
								</TooltipContent>
							</Tooltip>
						</TooltipProvider>
						<div className="flex items-center bg-gray-700/50 border border-white/20 rounded-lg">
							<Button
								variant="ghost"
								size="sm"
								className={`h-9 px-3 text-white hover:bg-white/20 ${viewMode === 'grid' ? 'bg-[#5b9fe3]' : ''}`}
								onClick={() => setViewMode('grid')}
							>
								<LayoutGrid className="w-4 h-4" />
							</Button>
							<Button
								variant="ghost"
								size="sm"
								className={`h-9 px-3 text-white hover:bg-white/20 ${viewMode === 'list' ? 'bg-[#5b9fe3]' : ''}`}
								onClick={() => setViewMode('list')}
							>
								<List className="w-4 h-4" />
							</Button>
						</div>
					</div>
				</div>
			</div>

			<div className="space-y-6">
				{loading ? (
					<div className="flex justify-center py-8">
						<LoadingSpinner />
					</div>
				) : dashboards.length === 0 ?
					(
						<Card>
							<CardContent className="p-12 text-center">
								<Grid className="h-16 w-16 mx-auto mb-4 text-gray-400" />
								<h3 className="text-xl font-semibold text-gray-700 mb-2">No dashboards found</h3>
								<p className="text-gray-600 mb-6 font-semibold">Create your first dashboard to get started</p>
								<div className="flex justify-center space-x-4">
									<Link href="/dashboards/recommendations">
										<Button className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] text-gray-100 font-semibold">
											<Plus className="w-4 h-4 mr-2" />
											Create A Dashboard
										</Button>
									</Link>
								</div>
							</CardContent>
						</Card>
					) : (
						<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
							{dashboards.map(dashboard => (
								<Link href={`/dashboards/${dashboard.id}`} key={dashboard.id}>
									<Card
										className="overflow-hidden cursor-pointer hover:shadow-2xl transition-all duration-300 transform hover:-translate-y-1 group relative"
									>
										{/* Gradient Header with Metrics */}
										<div className={`bg-gradient-to-br from-[#063232] to-[#0a4a4a] p-6 text-white relative`}>
											{/* Update Notification */}
											{dashboard.hasUpdate && (
												<div className="absolute top-3 right-3">
													<button
														// onClick={(e) => dismissUpdate(dashboard.id, e)}
														className="bg-red-500 rounded-full p-1.5 animate-pulse hover:bg-red-600 transition-colors"
													>
														<Bell className="w-3.5 h-3.5" />
													</button>
												</div>
											)}

											{/* Pin Button */}
											<button
												// onClick={(e) => togglePin(dashboard.id, e)}
												className="absolute top-3 left-3 hover:scale-110 transition-transform"
											>
												<Star
													className={`w-5 h-5 ${dashboard.isPinned ? 'fill-yellow-300 text-yellow-300' : 'text-white/60'}`}
												/>
											</button>

											<div className="mt-8 mb-6">
												<h3 className="text-gray-100 mb-2">{dashboard.name}</h3>
											</div>

											{/* Metrics Display */}
											{/* <div className="grid grid-cols-2 gap-4 mt-4">
												{dashboard.metrics.map((metric: any, index: number) => (
													<div key={index} className="bg-white/10 backdrop-blur-sm rounded-lg p-3">
														<div className="text-white/80">{metric.label}</div>
														<div className="text-white mt-1">{metric.value}</div>
														<div className={`flex items-center gap-1 mt-1 ${metric.trend === 'up' ? 'text-green-300' : 'text-red-300'
															}`}>
															{metric.trend === 'up' ? (
																<ArrowUpRight className="w-3 h-3" />
															) : (
																<ArrowDownRight className="w-3 h-3" />
															)}
															<span>{Math.abs(metric.change)}%</span>
														</div>
													</div>
												))}
											</div> */}
										</div>

										{/* Card Footer */}
										<div className="p-4 bg-white">
											<p className="text-gray-600 mb-3">{dashboard.description}</p>
											<div className="flex items-center justify-between text-gray-500">
												<div className="flex items-center gap-2">
													<BarChart3 className="w-4 h-4" />
													<span>{dashboard.chartCount} charts</span>
												</div>
												<div className="flex items-center gap-2">
													<Calendar className="w-4 h-4" />
													<span>{getTimeAgo(dashboard.updated_at)}</span>
												</div>
											</div>
										</div>
									</Card>
								</Link>
							))}
						</div>
					)}
			</div>
		</div>
	)
}