'use client'

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { dashboardAPI } from '@/lib/api/dashboards';
import { coreDataAPI } from '@/lib/api/core-data';
import { DashboardCreationProgress } from '@/components/dashboards/DashboardCreationProgress';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import TableSelection from '@/components/dashboards/table-selection';
import {
	ArrowLeft, AlertCircle, CheckCircle, Sparkles, LayoutDashboard
} from 'lucide-react';
import { useAuth } from '@/contexts/auth-context';
import LoadingSpinner from '@/components/ui/loading-spinner';
import Link from 'next/link';

export default function CreateDashboardPage() {
	const searchParams = useSearchParams();

	const [name, setName] = useState('');
	const [description, setDescription] = useState('');
	const [kpis, setKpis] = useState('');
	const [visualizations, setVisualizations] = useState('');

	const [loading, setLoading] = useState(false);
	const [error, setError] = useState('');
	const [success, setSuccess] = useState('');
	const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
	const [allTablesData, setAllTablesData] = useState<any>(null);
	const [selectedTables, setSelectedTables] = useState<Array<{ value: string; label: string }>>([]);
	const [isFromRecommendation, setIsFromRecommendation] = useState(false);

	const router = useRouter();
	const { loading: authLoading } = useAuth();

	// Helper to format table names (same as table-selection component)
	const formatTableName = (tableName: string) => {
		return tableName.replace(/_/g, ' ').split(' ').map(word =>
			word.charAt(0).toUpperCase() + word.slice(1)
		).join(' ');
	};

	const loadTablesData = async () => {
		try {
			const tablesData = await coreDataAPI.getAllTablesData(5);
			setAllTablesData(tablesData)
			return tablesData;
		} catch (error) {
			console.error('Failed to load tables data:', error)
			setAllTablesData(null)
			return null;
		}
	}

	// Load tables data and auto-populate from search params (recommendation)
	useEffect(() => {
		const init = async () => {
			setLoading(true);
			await loadTablesData();

			// Auto-populate from search params (coming from recommendations page)
			const paramName = searchParams.get('name');
			const paramDescription = searchParams.get('description');
			const paramTables = searchParams.get('tables');
			const paramKpis = searchParams.get('kpis');

			if (paramName || paramDescription || paramTables) {
				setIsFromRecommendation(true);
				if (paramName) setName(paramName);
				if (paramDescription) setDescription(paramDescription);
				if (paramKpis) setKpis(paramKpis);
				if (paramTables) {
					const tableNames = paramTables.split(',').map(t => t.trim()).filter(Boolean);
					setSelectedTables(tableNames.map(t => ({
						value: t,
						label: formatTableName(t)
					})));
				}
			}

			setLoading(false);
		}

		init();
	}, [])

	// Function to format the final query
	const formatDashboardQuery = () => {
		let query = description.trim();

		if (kpis.trim()) {
			const kpiList = kpis.split(',').map(k => k.trim()).filter(k => k);
			query += `. KPIs: [${kpiList.join(', ')}]`;
		}

		if (visualizations.trim()) {
			const vizList = visualizations.split(',').map(v => v.trim()).filter(v => v);
			query += `, Visualizations: [${vizList.join(', ')}]`;
		}

		return query;
	};

	const handleCreateDashboard = async () => {
		try {
			setError('');
			setSuccess('');

			const taskResponse = await dashboardAPI.createDashboardFromTables({
				dashboard_name: name,
				query: formatDashboardQuery(),
				table_names: selectedTables.map(t => t.value),
			});

			console.log('Dashboard task started:', taskResponse.id);
			setActiveTaskId(taskResponse.id);
		} catch (err: any) {
			console.error('Error creating dashboard', err);
			setError('Failed to start dashboard creation. Please try again.');
		}
	};

	const handleTaskComplete = (dashboardId: number) => {
		setSuccess('Dashboard created successfully!');
		setLoading(false);

		setTimeout(() => {
			router.push(`/dashboards/${dashboardId}`);
		}, 1500);
	};

	const handleTaskError = (errorMessage: string) => {
		console.error('Dashboard creation failed:', errorMessage);
		setError(errorMessage || 'Failed to create dashboard. Please try again.');
		setLoading(false);
		setActiveTaskId(null);
	};

	if (authLoading || loading) {
		return (
			<div className="flex items-center justify-center min-h-[calc(100vh-80px)]">
				<LoadingSpinner size="lg" />
			</div>
		)
	}

	return (
		<div className="max-w-3xl mx-auto p-6 space-y-8">
			{/* Header */}
			<div className="flex items-center gap-4">
				<Link href={isFromRecommendation ? "/dashboards/recommendations" : "/dashboards"}>
					<Button variant="ghost" size="sm" className="h-9 w-9 p-0">
						<ArrowLeft className="h-4 w-4 text-black hover:text-white" />
					</Button>
				</Link>
				<div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] flex items-center justify-center shadow-md">
					<LayoutDashboard className="w-5 h-5 text-white" />
				</div>
				<div>
					<h1 className="text-2xl font-bold text-gray-900">Create New Dashboard</h1>
					<p className="text-gray-500 text-sm mt-0.5">
						{isFromRecommendation
							? 'Review and customize before creating'
							: 'Configure your custom dashboard'
						}
					</p>
				</div>
			</div>

			{/* Error Message */}
			{error && (
				<div className="bg-red-50 border border-red-200 rounded-xl p-4">
					<div className="flex items-center">
						<AlertCircle className="h-5 w-5 text-red-500 mr-3 flex-shrink-0" />
						<p className="text-red-700 text-sm font-medium">{error}</p>
					</div>
				</div>
			)}

			{/* Success Message */}
			{success && (
				<div className="bg-green-50 border border-green-200 rounded-xl p-4">
					<div className="flex items-center">
						<CheckCircle className="h-5 w-5 text-green-600 mr-3 flex-shrink-0" />
						<p className="text-green-700 text-sm font-medium">{success}</p>
					</div>
				</div>
			)}

			<div>
				{activeTaskId
					? (
						<DashboardCreationProgress
							taskId={activeTaskId}
							onComplete={handleTaskComplete}
							onError={handleTaskError}
						/>
					) : (
						<>
							{isFromRecommendation && (
								<div className="flex items-center gap-2 mb-6 px-4 py-3 bg-blue-50 border border-blue-200 rounded-xl">
									<Sparkles className="h-5 w-5 text-blue-600 flex-shrink-0" />
									<p className="text-blue-700 text-sm font-medium">
										Pre-filled from recommendation. Feel free to modify any field before creating.
									</p>
								</div>
							)}

							{/* Form Card */}
							<div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
								{/* Card header */}
								<div className="px-6 py-4 border-b border-gray-100 bg-gray-50/50">
									<h2 className="text-base font-semibold text-gray-900">Dashboard Configuration</h2>
								</div>

								<div className="p-6 space-y-5">
									{/* Name + Tables row */}
									<div className="flex items-start gap-4">
										<div className="flex-1">
											<label htmlFor="dashboard-name" className="block text-sm font-medium text-gray-700 mb-1.5">
												Dashboard Name <span className="text-red-500">*</span>
											</label>
											<Input
												id="dashboard-name"
												type="text"
												placeholder="Enter dashboard name"
												value={name}
												onChange={(e) => setName(e.target.value)}
												className="!bg-white border border-gray-300 text-black focus:border-[#5b9fe3] focus:ring-[#5b9fe3]/20"
												required
											/>
										</div>
										<div className="pt-7">
											<TableSelection
												selectedTables={selectedTables}
												setSelectedTables={setSelectedTables}
												allTablesData={allTablesData}
											/>
										</div>
									</div>

									{/* Description */}
									<div>
										<label htmlFor="dashboard-description" className="block text-sm font-medium text-gray-700 mb-1.5">
											Dashboard Description <span className="text-red-500">*</span>
										</label>
										<Input
											id="dashboard-description"
											type="text"
											placeholder="e.g., An AR dashboard using company's financial tables in AED"
											value={description}
											onChange={(e) => setDescription(e.target.value)}
											className="!bg-white border border-gray-300 text-black focus:border-[#5b9fe3] focus:ring-[#5b9fe3]/20"
										/>
									</div>

									{/* KPIs */}
									<div>
										<label htmlFor="dashboard-kpis" className="block text-sm font-medium text-gray-700 mb-1.5">
											KPIs <span className="text-gray-400 font-normal">(optional)</span>
										</label>
										<Input
											id="dashboard-kpis"
											type="text"
											placeholder="e.g., Total Accounts Receivable Q1, Total Collections Q1, Day Sales Outstanding Q1"
											value={kpis}
											onChange={(e) => setKpis(e.target.value)}
											className="!bg-white border border-gray-300 text-black focus:border-[#5b9fe3] focus:ring-[#5b9fe3]/20"
										/>
										<p className="text-xs text-gray-400 mt-1.5">Separate multiple KPIs with commas</p>
									</div>

									{/* Visualizations */}
									<div>
										<label htmlFor="dashboard-visualizations" className="block text-sm font-medium text-gray-700 mb-1.5">
											Visualizations <span className="text-gray-400 font-normal">(optional)</span>
										</label>
										<Input
											id="dashboard-visualizations"
											type="text"
											placeholder="e.g., Accounts Receivable by Aging Bucket (Q1 2025), Top 10 Customers by Outstanding Receivables"
											value={visualizations}
											onChange={(e) => setVisualizations(e.target.value)}
											className="!bg-white border border-gray-300 text-black focus:border-[#5b9fe3] focus:ring-[#5b9fe3]/20"
										/>
										<p className="text-xs text-gray-400 mt-1.5">Separate multiple visualizations with commas</p>
									</div>

									{/* Submit */}
									<div className="pt-2">
										<Button
											onClick={handleCreateDashboard}
											disabled={!name || selectedTables.length === 0 || !description.trim()}
											className="w-full bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] text-white font-semibold py-2.5 shadow-md hover:shadow-lg transition-shadow disabled:opacity-50"
										>
											<Sparkles className="w-4 h-4 mr-2" />
											Create Dashboard
										</Button>
									</div>
								</div>
							</div>
						</>
					)}
			</div>
		</div>
	)
}
