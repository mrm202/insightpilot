'use client'

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { dashboardAPI } from '@/lib/api/dashboards';
import { Button } from '@/components/ui/button';
import {
	ArrowLeft, AlertCircle, RefreshCw, ArrowRight, LayoutDashboard, Sparkles, PenLine
} from 'lucide-react';
import { useAuth } from '@/contexts/auth-context';
import LoadingSpinner from '@/components/ui/loading-spinner';
import Link from 'next/link';

interface DashboardRecommendation {
	recommendation: string
	description: string
	tables: string[]
	kpis?: string[]
	complexity: string
	business_value: string
}

const CARD_ACCENTS = [
	{ accent: '#4C78A8', light: '#E8EFF7' },
	{ accent: '#54A24B', light: '#E6F4E4' },
	{ accent: '#F58518', light: '#FEF0E0' },
	{ accent: '#72B7B2', light: '#E4F1F0' },
	{ accent: '#B279A2', light: '#F2E8EF' },
	{ accent: '#E45756', light: '#FDEAEA' },
	{ accent: '#9D755D', light: '#F0EAE5' },
	{ accent: '#FF9DA6', light: '#FFF0F2' },
];

export default function RecommendationsPage() {
	const [loading, setLoading] = useState(false);
	const [loadingRecommendations, setLoadingRecommendations] = useState(false);
	const [error, setError] = useState('');
	const [recommendations, setRecommendations] = useState<DashboardRecommendation[]>([]);

	const router = useRouter();
	const { loading: authLoading } = useAuth();

	useEffect(() => {
		const fetchRecommendations = async () => {
			try {
				setLoading(true)
				const data = await dashboardAPI.getDashboardRecommendations()
				setRecommendations(data.recommendations)
			} catch (err: any) {
				console.error('Error fetching recommendations:', err)
				setError(err.message || 'Failed to load dashboard recommendations')
			} finally {
				setLoading(false)
			}
		}

		fetchRecommendations()
	}, [])

	const handleGenerateNewRecommendations = async () => {
		try {
			setLoadingRecommendations(true);
			setError('');
			const data = await dashboardAPI.getDashboardRecommendations(true);
			setRecommendations(data.recommendations);
		} catch (err: any) {
			console.error('Error regenerating recommendations:', err);
			setError(err.message || 'Failed to regenerate recommendations');
		} finally {
			setLoadingRecommendations(false);
		}
	};

	const handleCreateFromRecommendation = (rec: DashboardRecommendation) => {
		const params = new URLSearchParams();
		params.set('name', rec.recommendation);
		params.set('description', rec.description);
		params.set('tables', rec.tables.join(','));
		if (rec.kpis && rec.kpis.length > 0) {
			params.set('kpis', rec.kpis.join(','));
		}
		router.push(`/dashboards/create?${params.toString()}`);
	};

	if (authLoading || loading) {
		return (
			<div className="flex items-center justify-center min-h-[calc(100vh-80px)]">
				<LoadingSpinner size="lg" />
			</div>
		)
	}

	return (
		<div className="max-w-6xl mx-auto p-6 space-y-8">
			{/* Header */}
			<div className="flex items-center justify-between">
				<div className="flex items-center gap-4">
					<Link href="/dashboards">
						<Button variant="ghost" size="sm" className="h-9 w-9 p-0">
							<ArrowLeft className="h-4 w-4 text-black hover:text-white" />
						</Button>
					</Link>
					<div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] flex items-center justify-center shadow-md">
						<Sparkles className="w-5 h-5 text-white" />
					</div>
					<div>
						<h1 className="text-2xl font-bold text-gray-900">Create a Dashboard</h1>
						<p className="text-gray-500 text-sm mt-0.5">Choose from AI-powered suggestions or start from scratch</p>
					</div>
				</div>
				<Button
					onClick={handleGenerateNewRecommendations}
					disabled={loadingRecommendations}
					variant="outline"
					className="border-gray-300 text-gray-700 hover:bg-gray-50 font-medium"
				>
					<RefreshCw className={`h-4 w-4 mr-2 ${loadingRecommendations ? 'animate-spin' : ''}`} />
					Regenerate
				</Button>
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

			{/* Recommendations Grid */}
			{loadingRecommendations ? (
				<div className="flex flex-col items-center justify-center py-16 gap-3">
					<LoadingSpinner size="lg" />
					<p className="text-gray-500 text-sm">Generating recommendations...</p>
				</div>
			) : recommendations.length === 0 ? (
				<div className="text-center py-16">
					<LayoutDashboard className="h-12 w-12 mx-auto mb-4 text-gray-300" />
					<h3 className="text-lg font-semibold text-gray-700 mb-1">No recommendations yet</h3>
					<p className="text-gray-500 text-sm">Click Regenerate to get AI-powered suggestions</p>
				</div>
			) : (
				<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
					{recommendations.map((rec, index) => {
						const color = CARD_ACCENTS[index % CARD_ACCENTS.length];
						return (
							<div
								key={index}
								className="group bg-white rounded-xl border border-gray-200 overflow-hidden shadow-sm hover:shadow-lg transition-all duration-200 hover:-translate-y-0.5 flex flex-col cursor-pointer"
								onClick={() => handleCreateFromRecommendation(rec)}
							>
								{/* Top accent line */}
								<div className="h-1" style={{ background: color.accent }} />

								{/* Card body */}
								<div className="flex-1 p-5 flex flex-col">
									<div className="flex items-start gap-3 mb-3">
										<div
											className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5"
											style={{ backgroundColor: color.light }}
										>
											<LayoutDashboard className="w-4.5 h-4.5" style={{ color: color.accent }} />
										</div>
										<h3 className="text-base font-semibold text-gray-900 leading-snug">
											{rec.recommendation}
										</h3>
									</div>
									<p className="text-sm text-gray-500 leading-relaxed flex-1">
										{rec.description}
									</p>
								</div>

								{/* Footer */}
								<div className="px-5 pb-4">
									<div
										className="flex items-center justify-center gap-2 w-full py-2 rounded-lg text-sm font-semibold transition-all duration-200 group-hover:shadow-sm"
										style={{
											backgroundColor: color.light,
											color: color.accent,
										}}
									>
										Create Dashboard
										<ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
									</div>
								</div>
							</div>
						);
					})}
				</div>
			)}

			{/* Manual creation card */}
			<div className="flex justify-center pt-2 pb-4">
				<Link href="/dashboards/create" className="w-full max-w-sm">
					<div className="group bg-white rounded-xl border-2 border-dashed border-gray-300 hover:border-[#5b9fe3] p-6 text-center transition-all duration-200 hover:shadow-md cursor-pointer">
						<div className="w-10 h-10 rounded-xl bg-gray-100 group-hover:bg-[#E8EFF7] flex items-center justify-center mx-auto mb-3 transition-colors duration-200">
							<PenLine className="w-5 h-5 text-gray-400 group-hover:text-[#5b9fe3] transition-colors duration-200" />
						</div>
						<p className="text-sm font-semibold text-gray-700 group-hover:text-[#3a7fc4] transition-colors duration-200">
							Create manually from scratch
						</p>
						<p className="text-xs text-gray-400 mt-1">Choose your own tables, KPIs, and charts</p>
					</div>
				</Link>
			</div>
		</div>
	)
}
