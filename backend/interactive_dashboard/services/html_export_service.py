import json
from datetime import datetime, date
from typing import Any

class DashboardExportService:
    """
    Service to generate Tailwind + Plotly.js HTML exports.
    Injects the full dashboard JSON payload into the client-side for rendering.
    """

    def __init__(self):
        self.template_version = "2.3"

    def _json_serial(self, obj):
        """JSON serializer for objects not serializable by default json code"""
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return str(obj)

    def generate_html(self, dashboard_data: dict) -> str:
        """
        Generates the standalone HTML file using Plotly for charts.
        :param dashboard_data: A dictionary representation of the full dashboard object.
        """
        
        # Serialize the entire data structure to inject into the JS variable
        json_payload = json.dumps(dashboard_data, default=self._json_serial)

        # distinct title handling
        dash_name = dashboard_data.get('dashboard_name', 'Dashboard')
        if not dash_name or dash_name == "string":
            dash_name = dashboard_data.get('analysis_results', {}).get('dashboard_metadata', {}).get('name', 'AI Analysis Dashboard')

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{dash_name} - Export</title>
            
            <script src="https://cdn.tailwindcss.com"></script>
            <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
            
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
                body {{ font-family: 'Inter', sans-serif; background-color: #f8fafc; }}
                .card-hover {{ transition: all 0.3s ease; }}
                .card-hover:hover {{ transform: translateY(-2px); box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1); }}
                
                /* Custom Scrollbar */
                ::-webkit-scrollbar {{ width: 8px; }}
                ::-webkit-scrollbar-track {{ background: #f1f1f1; }}
                ::-webkit-scrollbar-thumb {{ background: #cbd5e1; border-radius: 4px; }}
                ::-webkit-scrollbar-thumb:hover {{ background: #94a3b8; }}

                .kpi-card {{ border-left: 4px solid transparent; }}
                .kpi-card.high {{ border-left-color: #ef4444; }}
                .kpi-card.medium {{ border-left-color: #f97316; }}
                .kpi-card.low {{ border-left-color: #3b82f6; }}
            </style>
        </head>
        <body class="text-slate-800">

            <nav class="bg-white border-b border-slate-200 sticky top-0 z-50">
                <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div class="flex items-center justify-between h-16">
                        <div class="flex items-center gap-3">
                            <div class="bg-indigo-600 p-2 rounded-lg shadow-sm">
                                <i class="fa-solid fa-chart-simple text-white"></i>
                            </div>
                            <div>
                                <h1 class="font-bold text-xl tracking-tight text-slate-900" id="dashboard-title">Loading...</h1>
                                <div class="flex items-center gap-2 text-xs text-slate-500">
                                    <span id="dashboard-date"></span>
                                    <span>•</span>
                                    <span id="dashboard-records"></span>
                                </div>
                            </div>
                        </div>
                        <div class="flex items-center gap-3">
                            <button onclick="window.print()" class="flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-sm font-medium transition">
                                <i class="fa-solid fa-print"></i> Print
                            </button>
                        </div>
                    </div>
                </div>
            </nav>

            <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                
                <div id="quality-banner" class="mb-8 hidden">
                    <div class="bg-indigo-900 rounded-xl p-6 text-white shadow-lg overflow-hidden relative">
                        <div class="absolute top-0 right-0 p-4 opacity-10"><i class="fa-solid fa-database text-9xl"></i></div>
                        <h2 class="text-lg font-semibold mb-4">Data Quality Assessment</h2>
                        <div class="grid grid-cols-2 md:grid-cols-4 gap-6 relative z-10" id="quality-metrics">
                        </div>
                    </div>
                </div>

                <div class="mb-8">
                    <h2 class="text-xl font-bold text-slate-800 mb-4 flex items-center">
                        <i class="fa-solid fa-gauge-high mr-2 text-indigo-600"></i> Key Performance Indicators
                    </h2>
                    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4" id="kpi-container">
                    </div>
                </div>

                <div class="mb-8">
                    <h2 class="text-xl font-bold text-slate-800 mb-4 flex items-center">
                        <i class="fa-solid fa-chart-area mr-2 text-blue-600"></i> Detailed Analysis
                    </h2>
                    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6" id="charts-container">
                    </div>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    <div class="lg:col-span-2">
                        <div class="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden h-full">
                            <div class="p-4 border-b border-slate-100 bg-slate-50 flex justify-between items-center">
                                <h3 class="font-bold text-slate-800">
                                    <i class="fa-solid fa-lightbulb text-amber-500 mr-2"></i> Strategic Insights
                                </h3>
                            </div>
                            <div class="p-4 space-y-3" id="insights-container">
                            </div>
                        </div>
                    </div>
                    
                    <div class="lg:col-span-1">
                         <div class="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden h-full">
                            <div class="p-4 border-b border-slate-100 bg-slate-50">
                                <h3 class="font-semibold text-slate-800 text-red-600">
                                    <i class="fa-solid fa-triangle-exclamation mr-2"></i> Anomalies
                                </h3>
                            </div>
                            <div class="p-4 space-y-3" id="anomaly-container">
                            </div>
                        </div>
                    </div>
                </div>
            </main>

            <footer class="max-w-7xl mx-auto px-4 py-6 text-center text-slate-400 text-xs">
                Generated by AI Analysis Engine • Version {self.template_version}
            </footer>

            <script>
                window.dashboardData = {json_payload};
            </script>

            <script>
                document.addEventListener('DOMContentLoaded', function() {{
                    const data = window.dashboardData;
                    if(!data) return;

                    const results = data.analysis_results || {{}};
                    const metadata = results.dashboard_metadata || {{}};
                    const stats = results.dataset_statistics || {{}};
                    const layout = data.layout_config || {{ components: [] }};

                    // --- 1. Header & Meta ---
                    document.getElementById('dashboard-title').innerText = data.dashboard_name || metadata.name || "Analysis Dashboard";
                    document.getElementById('dashboard-date').innerText = new Date().toLocaleDateString();
                    document.getElementById('dashboard-records').innerText = `${{stats.rows || 0}} Records Analyzed`;

                    // --- 2. Data Quality ---
                    const quality = results.comprehensive_data_quality;
                    if (quality) {{
                        document.getElementById('quality-banner').classList.remove('hidden');
                        const qContainer = document.getElementById('quality-metrics');
                        
                        const metrics = [
                            {{ l: 'Overall Score', v: quality.overall_score, i: 'fa-star' }},
                            {{ l: 'Completeness', v: quality.completeness_score, i: 'fa-circle-half-stroke' }},
                            {{ l: 'Accuracy', v: quality.accuracy_score, i: 'fa-bullseye' }},
                            {{ l: 'Timeliness', v: quality.timeliness_score, i: 'fa-clock' }}
                        ];

                        metrics.forEach(m => {{
                            qContainer.innerHTML += `
                                <div class="flex items-center gap-3">
                                    <div class="bg-white/10 p-2 rounded text-indigo-200"><i class="fa-solid ${{m.i}}"></i></div>
                                    <div>
                                        <div class="text-2xl font-bold">${{m.v}}%</div>
                                        <div class="text-xs text-indigo-200 uppercase tracking-wider">${{m.l}}</div>
                                    </div>
                                </div>
                            `;
                        }});
                    }}

                    // --- 3. KPIs ---
                    const kpiContainer = document.getElementById('kpi-container');
                    let kpiComponents = (layout.components || []).filter(c => c.component_type === 'advanced_kpi');
                    let kpiDataList = [];
                    
                    if (kpiComponents.length > 0) {{
                        kpiDataList = kpiComponents.map(c => {{
                            const kpiData = c.data_source?.kpi_data || c.config || {{}};
                            return {{
                                name: c.title || kpiData.name || 'Metric',
                                value: kpiData.calculated_value,
                                value_formatted: kpiData.value_formatted,
                                description: kpiData.description || '',
                                category: kpiData.category,
                                priority: c.config?.priority || 'medium'
                            }};
                        }});
                    }} else {{
                        kpiDataList = results.enhanced_metrics?.kpis || [];
                    }}
                    
                    if (kpiDataList.length === 0) {{
                        kpiContainer.innerHTML = '<div class="col-span-4 text-center text-slate-400 italic">No KPIs available</div>';
                    }}

                    kpiDataList.forEach(kpi => {{
                        const rawVal = kpi.value !== undefined ? kpi.value : kpi.calculated_value;
                        const val = kpi.value_formatted && kpi.value_formatted !== '0' ? kpi.value_formatted : 
                                    (parseFloat(rawVal || 0).toLocaleString());
                        
                        const priority = kpi.priority || 'medium';
                        let icon = 'fa-chart-pie';
                        const nameLower = (kpi.name || '').toLowerCase();
                        if(nameLower.includes('revenue') || nameLower.includes('amount') || nameLower.includes('sales')) icon = 'fa-money-bill-wave';
                        else if(nameLower.includes('units') || nameLower.includes('count')) icon = 'fa-cubes';
                        else if(nameLower.includes('time') || nameLower.includes('date')) icon = 'fa-calendar-check';
                        else if(nameLower.includes('growth') || nameLower.includes('rate') || nameLower.includes('aov')) icon = 'fa-arrow-trend-up';

                        kpiContainer.innerHTML += `
                            <div class="bg-white rounded-xl p-5 shadow-sm border border-slate-200 card-hover relative overflow-hidden kpi-card ${{priority}}">
                                <div class="flex justify-between items-start mb-2">
                                    <div>
                                        <p class="text-xs font-bold text-slate-400 uppercase tracking-wide" title="${{kpi.description || ''}}">${{kpi.name}}</p>
                                        <h3 class="text-2xl font-bold text-slate-800 mt-1">${{val}}</h3>
                                    </div>
                                    <div class="h-8 w-8 rounded-full bg-slate-50 flex items-center justify-center text-slate-400">
                                        <i class="fa-solid ${{icon}}"></i>
                                    </div>
                                </div>
                                <div class="flex items-center justify-between mt-3">
                                    <span class="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-500 font-medium capitalize">${{kpi.category || 'Metric'}}</span>
                                </div>
                            </div>
                        `;
                    }});

                    // --- 4. Charts (Plotly Integration) ---
                    const chartsContainer = document.getElementById('charts-container');
                    const components = layout.components || [];

                    const allowedTypes = [
                        'bar', 'line', 'pie', 'scatter', 'heatmap', 'treemap', 'horizontal_bar', 'big_number',
                        'bar_chart', 'line_chart', 'pie_chart'
                    ];

                    const visualComponents = components.filter(c => 
                        allowedTypes.includes(c.component_type) && c.component_type !== 'advanced_kpi'
                    );

                    if(visualComponents.length === 0) {{
                        chartsContainer.innerHTML = `<div class="col-span-2 text-center text-slate-400 italic py-10">No visual charts configured in layout.</div>`;
                    }}

                    visualComponents.forEach((comp, index) => {{
                        const chartWrapper = document.createElement('div');
                        chartWrapper.className = "bg-white rounded-xl shadow-sm border border-slate-200 p-4 flex flex-col";
                        
                        if((comp.position?.w || 6) >= 6 || comp.config?.chart_size === 'large') {{
                            chartWrapper.classList.add('lg:col-span-2');
                        }} else {{
                            chartWrapper.classList.add('lg:col-span-1');
                        }}

                        const chartId = `plotly-viz-${{index}}`;
                        chartWrapper.innerHTML = `
                            <div class="flex items-center justify-between mb-2">
                                <h3 class="font-bold text-slate-700">${{comp.title || 'Untitled Chart'}}</h3>
                                <div class="text-slate-300 text-xs"><i class="fa-solid fa-chart-column"></i></div>
                            </div>
                            <div id="${{chartId}}" class="w-full flex-grow" style="min-height: 400px;"></div>
                        `;
                        chartsContainer.appendChild(chartWrapper);

                        let plotlyData = [];
                        let plotlyLayout = {{}};
                        
                        const src = comp.data_source?.plotly_config || comp.config?.plotly_config;
                        
                        if (src) {{
                            plotlyData = src.data || [];
                            plotlyLayout = src.layout || {{}};
                        }}

                        // --- FIX FOR TREEMAP: Auto-calculate values if missing but raw data exists ---
                        plotlyData.forEach(trace => {{
                            if (trace.type === 'treemap') {{
                                // Check if 'values' is empty but 'x' (labels repeated) and 'y' (values repeated) are present
                                if ((!trace.values || trace.values.length === 0) && trace.x && trace.y) {{
                                    console.warn('Fixing empty values for Treemap:', comp.title);
                                    if (trace.labels && trace.labels.length > 0) {{
                                        // Aggregate y values for each unique label
                                        const calculatedValues = trace.labels.map(label => {{
                                            let sum = 0;
                                            for (let i = 0; i < trace.x.length; i++) {{
                                                if (trace.x[i] === label) {{
                                                    sum += parseFloat(trace.y[i]) || 0;
                                                }}
                                            }}
                                            return sum;
                                        }});
                                        trace.values = calculatedValues;
                                        // Ensure textinfo is set so numbers show up
                                        if(!trace.textinfo) trace.textinfo = "label+value+percent parent";
                                    }}
                                }}
                            }}
                        }});
                        // -------------------------------------------------------------------------

                        plotlyLayout.autosize = true;
                        if (!plotlyLayout.margin) plotlyLayout.margin = {{ l: 50, r: 20, t: 30, b: 50 }};
                        plotlyLayout.font = {{ family: 'Inter, sans-serif', color: '#475569' }};
                        plotlyLayout.paper_bgcolor = 'rgba(0,0,0,0)'; 
                        
                        if(plotlyData.length > 0) {{
                            Plotly.newPlot(chartId, plotlyData, plotlyLayout, {{responsive: true, displayModeBar: false}});
                        }} else {{
                            document.getElementById(chartId).innerHTML = '<div class="h-full flex items-center justify-center text-slate-400">Data not available</div>';
                        }}
                    }});

                    // --- 5. Insights ---
                    const insightsContainer = document.getElementById('insights-container');
                    let insights = results.strategic_business_insights?.key_insights || [];
                    const insightComp = components.find(c => c.component_type === 'insights_panel');
                    if(insightComp && insightComp.data_source?.insights) {{
                        insights = insightComp.data_source.insights;
                    }}

                    if(!insights || insights.length === 0) {{
                        insightsContainer.innerHTML = '<div class="text-sm text-slate-500 italic">No strategic insights generated.</div>';
                    }} else {{
                        let listHtml = '<ol class="list-decimal list-inside space-y-3">';
                        insights.forEach((ins, idx) => {{
                            const text = typeof ins === 'string' ? ins : (ins.business_context || ins.title || '');
                            listHtml += `
                                <li class="text-sm text-slate-700 leading-relaxed pl-1">${{text}}</li>
                            `;
                        }});
                        listHtml += '</ol>';
                        insightsContainer.innerHTML = listHtml;
                    }}

                    // --- 6. Anomalies ---
                    const anomalyContainer = document.getElementById('anomaly-container');
                    const anomalies = results.anomaly_detection?.anomaly_details || results.anomaly_detection?.issues || [];
                    
                    if(!anomalies || anomalies.length === 0) {{
                         anomalyContainer.innerHTML = '<div class="flex flex-col items-center justify-center h-32 text-slate-400 text-sm"><i class="fa-solid fa-check-circle text-2xl mb-2 text-emerald-500"></i>No anomalies detected</div>';
                    }} else {{
                        anomalies.forEach(a => {{
                            anomalyContainer.innerHTML += `
                                <div class="flex gap-3 items-start p-3 bg-red-50 rounded border border-red-100">
                                    <i class="fa-solid fa-triangle-exclamation text-red-500 mt-1"></i>
                                    <div>
                                        <div class="font-bold text-slate-700 text-sm">${{typeof a === 'string' ? a : (a.column || 'Issue')}}</div>
                                        <div class="text-xs text-slate-500">${{typeof a === 'string' ? '' : (a.business_impact || 'Check data integrity')}}</div>
                                    </div>
                                </div>
                            `;
                        }});
                    }}

                }});
            </script>
        </body>
        </html>
        """
        return html