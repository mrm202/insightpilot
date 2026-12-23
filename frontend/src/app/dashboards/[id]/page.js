'use client';

import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter, useParams } from 'next/navigation'
import { dashboardAPI } from '@/lib/api/dashboards';
import { useNotification } from '@/contexts/notification-context';
import { Button } from '@/components/ui/button';
import {
    Card, CardContent, CardHeader, CardTitle
} from '@/components/ui/card';
import LoadingSpinner from '@/components/ui/loading-spinner';
import {
    Trash2, Edit, ArrowLeft, LayoutDashboard, BarChart3, LineChart,
    PieChart, RefreshCw, TrendingUp, Maximize2, GripVertical, Save, MessageSquare, Clock
} from 'lucide-react';
import ChatEditPanel from '@/components/dashboards/ChatEditPanel';
import useCurrencyFormatter from '@/lib/hooks/useCurrencyFormat';
import DashboardChart from '@/components/dashboards/DashboardChart';
import { plotlyToRecharts } from '@/lib/utils/plotly-to-recharts';

// ---------------------------------------------------------------------------
// Module-level pure utilities — no closure deps, created once per module load
// ---------------------------------------------------------------------------

function truncateText(text, maxLength = 100) {
    if (text.length <= maxLength) return text;
    return text.slice(0, maxLength) + '... (click to expand)';
}

// Normalize insights: supports both string[] (new) and object[] (legacy) formats
function sortedInsights(insights) {
    return [...insights];
}

// Reorder an array by moving fromId to the position currently occupied by toId
function reorder(order, fromId, toId) {
    const result = [...order];
    const fromIdx = result.indexOf(fromId);
    const toIdx = result.indexOf(toId);
    if (fromIdx === -1 || toIdx === -1) return order;
    result.splice(fromIdx, 1);
    result.splice(toIdx, 0, fromId);
    return result;
}

// Base row height in pixels — one grid row = 340 px.
// Tall / mega sizes use 2 rows, so they get 340*2 minus the gap (24 px).
const ROW_PX = 340;
const GAP_PX = 24; // matches gap-6 (6 * 4px = 24px)

// Map a size key to Tailwind col/row-span classes
// sm   → 1×1 (default)   md-w → 2×1 (wide)
// md-h → 1×2 (tall)      lg   → 2×2 (mega)
function getSizeClasses(sizeKey) {
    const map = {
        'sm':   'lg:col-span-1 lg:row-span-1',
        'md-w': 'lg:col-span-2 lg:row-span-1',
        'md-h': 'lg:col-span-1 lg:row-span-2',
        'lg':   'lg:col-span-2 lg:row-span-2',
    };
    return map[sizeKey] ?? map['sm'];
}

// Pixels consumed by the chart card's header and footer — chart must not exceed the remainder.
// Header: icon + title row with p-4 + border (~65px). Footer: type + size row with p-3 + border (~41px).
const CARD_CHROME_PX = 65 + 41; // header + footer

// Map a size key to the chart's pixel height so it fits inside the card body.
function getChartHeight(sizeKey) {
    // Total card height for 1 row = ROW_PX; for 2 rows = ROW_PX * 2 + GAP_PX (row gap counted once).
    const totalCardHeight = (sizeKey === 'md-h' || sizeKey === 'lg')
        ? ROW_PX * 2 + GAP_PX
        : ROW_PX;
    // Subtract header + footer so the chart exactly fills the body area.
    return totalCardHeight - CARD_CHROME_PX;
}

// Placeholder edit-mode loggers — log the intended change to the console.
// API calls are omitted until the backend endpoints are ready (component_id strings
// are not valid numeric IDs for the PUT /dashboard-components/{id} endpoint yet).
function logAndSavePositionChange(panelType, movedId, newOrder) {
    console.log('[Edit] Position changed:', { panelType, movedId, newOrder });
    // TODO: call dashboardAPI.updateComponent(movedId, { position: { order: ... } }) once backend is ready
}

function logAndSaveResize(componentId, newSize) {
    console.log('[Edit] Chart resized:', { componentId, newSize });
    // TODO: call dashboardAPI.updateComponent(componentId, { visualization_config: { layout_size: newSize } }) once backend is ready
}

// Map (cols, rows) to size key
function gridUnitsToSizeKey(cols, rows) {
    if (cols >= 2 && rows >= 2) return 'lg';
    if (cols >= 2) return 'md-w';
    if (rows >= 2) return 'md-h';
    return 'sm';
}

const SIZE_LABELS = { sm: '1×1', 'md-w': '2×1', 'md-h': '1×2', lg: '2×2' };

// ---------------------------------------------------------------------------
// Size options used in the resize dropdown
// ---------------------------------------------------------------------------
const SIZE_OPTIONS = [
    { key: 'sm',   label: '1×1 (Default)' },
    { key: 'md-w', label: '2×1 (Wide)'    },
    { key: 'md-h', label: '1×2 (Tall)'    },
    { key: 'lg',   label: '2×2 (Mega)'    },
];

// ---------------------------------------------------------------------------
// Color palettes — cycle through by component index for visual variety
// ---------------------------------------------------------------------------
const KPI_COLORS = [
    { accent: '#4C78A8', light: '#E8EFF7' },  // Steel Blue
    { accent: '#54A24B', light: '#E6F4E4' },  // Forest Green
    { accent: '#E45756', light: '#FDEAEA' },  // Coral Red
    { accent: '#F58518', light: '#FEF0E0' },  // Amber
    { accent: '#72B7B2', light: '#E4F1F0' },  // Teal
    { accent: '#B279A2', light: '#F2E8EF' },  // Mauve
    { accent: '#FF9DA6', light: '#FFF0F2' },  // Soft Pink
    { accent: '#9D755D', light: '#F0EAE5' },  // Warm Brown
];

const VIZ_COLORS = [
    { bg: '#E8EFF7', text: '#3A5F8A', icon: '#4C78A8' },  // Blue
    { bg: '#E6F4E4', text: '#3A7A34', icon: '#54A24B' },  // Green
    { bg: '#FEF0E0', text: '#A05A10', icon: '#F58518' },  // Amber
    { bg: '#E4F1F0', text: '#4A8A86', icon: '#72B7B2' },  // Teal
    { bg: '#F2E8EF', text: '#7A4D6B', icon: '#B279A2' },  // Mauve
    { bg: '#FDEAEA', text: '#9E3A39', icon: '#E45756' },  // Coral
];

// Auto-size a chart based on its type and data point count
function autoSize(componentType, rechartsConfig) {
    const type = componentType || rechartsConfig?.chart_type;
    const dataLen = rechartsConfig?.data?.length || 0;
    if (type === 'line' || type === 'area') return 'md-w';
    if (type === 'bar' && dataLen > 6) return 'md-w';
    if (type === 'horizontal_bar') return 'md-w';
    if (type === 'scatter' && dataLen > 10) return 'md-w';
    return 'sm';
}

// ---------------------------------------------------------------------------
// Main page component
// ---------------------------------------------------------------------------
const DashboardView = () => {

    const router = useRouter()
    const params = useParams()
    const dashboardId = params?.id || ""

    const { formatValue } = useCurrencyFormatter();

    // ── Core data state ──────────────────────────────────────────────────────
    const [dashboardLoading, setDashboardLoading] = useState(true);
    const [selectedDashboard, setSelectedDashboard] = useState(null);
    const [isExpanded, setIsExpanded] = useState(false);
    const [grouped, setGrouped] = useState({});
    const [error, setError] = useState('');
    const { addNotification } = useNotification();

    // ── Refresh state ──────────────────────────────────────────────────────────
    const [isRefreshing, setIsRefreshing] = useState(false);

    // ── Chat panel state ───────────────────────────────────────────────────────
    const [chatPanelOpen, setChatPanelOpen] = useState(false);

    // ── Edit mode state ──────────────────────────────────────────────────────
    const [isEditing, setIsEditing] = useState(false);
    // Ordered arrays of component IDs — drive the render order
    const [kpiOrder, setKpiOrder] = useState([]);
    const [vizOrder, setVizOrder] = useState([]);
    // Map: componentId → size key ('sm' | 'md-w' | 'md-h' | 'lg')
    const [vizSizes, setVizSizes] = useState({});
    // Which chart's resize dropdown is open (null = none)
    const [openResizeMenu, setOpenResizeMenu] = useState(null);
    // Which card the drag is currently hovering over (for drop-zone highlight)
    const [dragOverId, setDragOverId] = useState(null);
    // Track whether the layout has been changed since last save/load
    const [layoutDirty, setLayoutDirty] = useState(false);
    const [savingLayout, setSavingLayout] = useState(false);
    // Set of component IDs marked for deletion (applied on Save)
    const [deletedIds, setDeletedIds] = useState(new Set());
    // Ref used to close the resize dropdown when clicking outside
    const resizeMenuRef = useRef(null);
    // ── Drag-to-resize state ─────────────────────────────────────────────────
    // Tracks the resize in-progress via a ref (avoids stale closures in mousemove)
    const resizingRef = useRef(null); // { id, startX, startY, colWidth }
    const [resizePreview, setResizePreview] = useState(null); // { id, sizeKey }
    // Ref to the visualisations grid container (needed to compute column width)
    const vizGridRef = useRef(null);
    // ── Recharts config state ─────────────────────────────────────────────────
    // Map: componentId → RechartsConfig (transformed from plotly or loaded from backend)
    const [rechartsConfigs, setRechartsConfigs] = useState({});

    const handleResizeStart = useCallback((e, componentId, currentSizeKey) => {
        e.preventDefault();
        e.stopPropagation();
        // Compute column width from the grid container
        const grid = vizGridRef.current;
        if (!grid) return;
        const colWidth = (grid.offsetWidth - GAP_PX) / 2;

        resizingRef.current = {
            id: componentId,
            startX: e.clientX,
            startY: e.clientY,
            colWidth,
            origSize: currentSizeKey,
        };
        setResizePreview({ id: componentId, sizeKey: currentSizeKey });

        const handleMouseMove = (moveE) => {
            const info = resizingRef.current;
            if (!info) return;
            const dx = moveE.clientX - info.startX;
            const dy = moveE.clientY - info.startY;

            // Thresholds: 40% of a column width or row height to trigger spanning
            const wideThreshold = info.colWidth * 0.4;
            const tallThreshold = ROW_PX * 0.4;

            const cols = dx > wideThreshold ? 2 : (dx < -wideThreshold ? 1 : (info.origSize === 'md-w' || info.origSize === 'lg' ? 2 : 1));
            const rows = dy > tallThreshold ? 2 : (dy < -tallThreshold ? 1 : (info.origSize === 'md-h' || info.origSize === 'lg' ? 2 : 1));

            const newKey = gridUnitsToSizeKey(cols, rows);
            setResizePreview({ id: info.id, sizeKey: newKey });
        };

        const handleMouseUp = () => {
            document.removeEventListener('mousemove', handleMouseMove);
            document.removeEventListener('mouseup', handleMouseUp);
            const info = resizingRef.current;
            resizingRef.current = null;
            setResizePreview((prev) => {
                if (prev && info) {
                    setVizSizes(s => ({ ...s, [info.id]: prev.sizeKey }));
                    logAndSaveResize(info.id, prev.sizeKey);
                    setLayoutDirty(true);
                }
                return null;
            });
        };

        document.addEventListener('mousemove', handleMouseMove);
        document.addEventListener('mouseup', handleMouseUp);
    }, []);

    // ── Close resize dropdown on outside click ───────────────────────────────
    useEffect(() => {
        if (!openResizeMenu) return;
        const handleOutsideClick = (e) => {
            if (resizeMenuRef.current && !resizeMenuRef.current.contains(e.target)) {
                setOpenResizeMenu(null);
            }
        };
        document.addEventListener('mousedown', handleOutsideClick);
        return () => document.removeEventListener('mousedown', handleOutsideClick);
    }, [openResizeMenu]);

    // ── Grouping helper ───────────────────────────────────────────────────────
    // Receives dashboardData directly to avoid reading stale state from closure.
    const groupComponents = (components, insights, dashboardData) => {
        const kpisFromComponents = components.filter(
            c => c.component_type === 'kpi' || c.component_type === 'advanced_kpi'
        );
        const visualizations = components.filter(
            c => c.component_type !== 'kpi' && c.component_type !== 'advanced_kpi' && c.component_type !== 'metric'
        );
        const metrics = components.filter(c => c.component_type === 'metric');

        // If there are no explicit metric components, try to derive from dashboard analysis results
        if (metrics.length === 0 && dashboardData?.analysis_results?.data_analysis?.metrics) {
            const derived = dashboardData.analysis_results.data_analysis.metrics.map((m, idx) => ({
                id: `derived-metric-${idx}`,
                component_type: 'metric',
                title: m.name,
                visualization_config: { value: m.value, formula: m.formula },
                position: { w: 3, h: 1 }
            }));
            return {
                metrics: derived,
                kpis: kpisFromComponents,
                visualizations,
                insights: sortedInsights(insights)
            };
        }

        return {
            metrics,
            kpis: kpisFromComponents,
            visualizations,
            insights: sortedInsights(insights)
        };
    };

    // ── Data loading ──────────────────────────────────────────────────────────
    const loadDashboard = useCallback(async (id) => {
        setDashboardLoading(true);
        setError('');
        try {
            const dashboardData = await dashboardAPI.getDashboard(id);
            setSelectedDashboard(dashboardData);

            try {
                // Prefer DashboardComponent rows (authoritative, includes edits/layout saves)
                // Fall back to layout_config.components for backward compatibility
                const componentsData = dashboardData.components || dashboardData.layout_config?.components || [];
                const insightsData = dashboardData.analysis_results?.strategic_business_insights?.key_insights || [];
                const groupedData = groupComponents(componentsData, insightsData, dashboardData);
                setGrouped(groupedData);

                // Sort KPIs by saved order if present, fallback to original array order
                const kpiList = (groupedData.kpis || []).slice();
                kpiList.sort((a, b) => {
                    const orderA = a.position?.order ?? Infinity;
                    const orderB = b.position?.order ?? Infinity;
                    return orderA - orderB;
                });
                setKpiOrder(kpiList.map(c => String(c.component_id || c.id)));

                // Sort visualizations by saved order if present, fallback to original array order
                const vizList = (groupedData.visualizations || []).slice();
                vizList.sort((a, b) => {
                    const orderA = a.position?.order ?? Infinity;
                    const orderB = b.position?.order ?? Infinity;
                    return orderA - orderB;
                });
                setVizOrder(vizList.map(c => String(c.component_id || c.id)));

                // Read saved layout_size from each component's position; null = needs auto-sizing
                const sizes = {};
                vizList.forEach(c => {
                    const id = String(c.component_id || c.id);
                    sizes[id] = c.position?.layout_size || null;
                });
                setVizSizes(sizes);
            } catch (err) {
                setGrouped(null);
            }

            addNotification({
                type: 'success',
                title: 'Dashboard Loaded',
                message: `Loaded "${dashboardData.name}"`
            });
        } catch (error) {
            const errorMessage = error.response?.data?.detail ||
                error.message || 'Failed to load dashboard';
            setError(errorMessage);

            if (error.response?.status === 401 || error.response?.status === 403) {
                addNotification({
                    type: 'error',
                    title: 'Authentication Required',
                    message: 'Please log in again to access this dashboard'
                });
                localStorage.removeItem('access_token');
                window.location.href = '/auth/login';
            } else {
                addNotification({
                    type: 'error',
                    title: 'Error',
                    message: errorMessage
                });
            }
        } finally {
            setDashboardLoading(false);
        }
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    const handleRefresh = useCallback(async () => {
        if (!dashboardId || isRefreshing) return;
        setIsRefreshing(true);
        try {
            // Re-execute stored SQL server-side to fetch latest data
            const result = await dashboardAPI.refreshDashboard(Number(dashboardId));
            addNotification({
                type: 'success',
                title: 'Data Refreshed',
                message: `${result.components_refreshed} component(s) updated with latest data`
            });
            // Clear recharts configs so they get re-transformed from fresh plotly data
            setRechartsConfigs({});
            // Reload dashboard UI with the fresh data
            await loadDashboard(dashboardId);
        } catch (error) {
            addNotification({
                type: 'error',
                title: 'Refresh Failed',
                message: error.message || 'Failed to refresh dashboard data'
            });
        } finally {
            setIsRefreshing(false);
        }
    }, [dashboardId, isRefreshing, loadDashboard, addNotification]);

    const toggleDeleteComponent = useCallback((id) => {
        setDeletedIds(prev => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
        });
        setLayoutDirty(true);
    }, []);

    const handleSaveLayout = useCallback(async () => {
        if (!dashboardId || savingLayout) return;
        setSavingLayout(true);
        try {
            // 1. Delete marked components on the backend
            const numDashId = Number(dashboardId);
            if (deletedIds.size > 0) {
                const deletePromises = Array.from(deletedIds).map(id =>
                    dashboardAPI.deleteComponent(numDashId, Number(id))
                );
                await Promise.all(deletePromises);

                // Remove deleted IDs from local order arrays
                setKpiOrder(prev => prev.filter(id => !deletedIds.has(id)));
                setVizOrder(prev => prev.filter(id => !deletedIds.has(id)));
            }

            // 2. Save the remaining layout (exclude deleted components)
            const kpiComponents = kpiOrder
                .filter(id => !deletedIds.has(id))
                .map((id, index) => ({
                    component_id: Number(id),
                    order: index,
                    layout_size: 'sm',
                }));
            const vizComponents = vizOrder
                .filter(id => !deletedIds.has(id))
                .map((id, index) => ({
                    component_id: Number(id),
                    order: index,
                    layout_size: vizSizes[id] || 'sm',
                }));
            const components = [...kpiComponents, ...vizComponents];
            if (components.length > 0) {
                await dashboardAPI.saveLayout(numDashId, components);
            }

            const deletedCount = deletedIds.size;
            setDeletedIds(new Set());
            setLayoutDirty(false);
            addNotification({
                type: 'success',
                title: 'Layout Saved',
                message: deletedCount > 0
                    ? `${deletedCount} component(s) deleted and layout saved.`
                    : 'Dashboard layout has been saved.',
            });

            // Reload dashboard to reflect deletions
            if (deletedCount > 0) {
                setRechartsConfigs({});
                await loadDashboard(dashboardId);
            }
        } catch (error) {
            addNotification({
                type: 'error',
                title: 'Save Failed',
                message: error.message || 'Failed to save layout.',
            });
        } finally {
            setSavingLayout(false);
        }
    }, [dashboardId, kpiOrder, vizOrder, vizSizes, deletedIds, savingLayout, addNotification, loadDashboard]);

    const getComponentIcon = useCallback((type, color = '#5b9fe3') => {
        switch (type) {
            case 'bar':  return <BarChart3  className="w-5 h-5" style={{ color }} />;
            case 'line': return <LineChart  className="w-5 h-5" style={{ color }} />;
            case 'pie':  return <PieChart   className="w-5 h-5" style={{ color }} />;
            case 'kpi':  return <TrendingUp className="w-5 h-5" style={{ color }} />;
            default:     return <BarChart3  className="w-5 h-5" style={{ color }} />;
        }
    }, []);

    // Render function: uses Recharts config (either from backend or freshly transformed)
    const renderComponentContent = useCallback((component, chartHeight = ROW_PX) => {
        const compId = String(component.component_id || component.id);
        const cfg = rechartsConfigs[compId];

        if (cfg) {
            return (
                <div className="card-body-fixed">
                    <DashboardChart rechartsConfig={cfg} height={chartHeight} />
                </div>
            );
        }

        // Fallback: no recharts config and no plotly data
        return (
            <div className="h-48 bg-[#e8f5e1]/50 border border-dashed border-[#6abb49]/40 rounded-xl flex items-center justify-center">
                <div className="text-center">
                    <div className="text-sm font-medium text-[#4a8a31] capitalize mb-1">
                        {component.component_type} Chart
                    </div>
                    <div className="text-xs text-[#5b9fe3]">
                        {component.data_source?.type === 'analysis' ? 'AI Analysis' : 'Live Data'}
                    </div>
                    <p className="text-xs text-gray-400 mt-2">(No renderable data found)</p>
                </div>
            </div>
        );
    }, [rechartsConfigs]);

    const handleDeleteDashboard = async (dashboardId, dashboardName) => {
        if (!confirm(`Are you sure you want to delete "${dashboardName}"? This action cannot be undone.`)) return;
        setDashboardLoading(true);
        try {
            await dashboardAPI.deleteDashboard(dashboardId);
            addNotification({
                type: 'success',
                title: 'Dashboard Deleted',
                message: `"${dashboardName}" has been deleted`
            });
            setSelectedDashboard(null);
            setGrouped(null);
            router.replace('/dashboards');
        } catch (error) {
            addNotification({
                type: 'error',
                title: 'Error',
                message: error.message || 'Failed to delete dashboard'
            });
        }
    };

    useEffect(() => {
        if (dashboardId) loadDashboard(dashboardId);
    }, [dashboardId, loadDashboard]);

    // ── Transform plotly configs to recharts on load ─────────────────────────
    useEffect(() => {
        if (!grouped?.visualizations || grouped.visualizations.length === 0) return;

        const configs = {};
        const toSave = []; // components that need their recharts config saved to backend

        for (const comp of grouped.visualizations) {
            const compId = String(comp.component_id || comp.id);

            // If backend already has the recharts config, use it directly
            if (comp.config_updated && comp.data_source?.recharts_config) {
                const cached = comp.data_source.recharts_config;
                // Back-fill unit from plotly if missing in cached config
                if (!cached.config?.unit && comp.data_source?.plotly_config) {
                    const fresh = plotlyToRecharts(comp.data_source.plotly_config, comp.component_type);
                    if (fresh?.config?.unit) {
                        cached.config = { ...cached.config, unit: fresh.config.unit };
                    }
                }
                configs[compId] = cached;
                continue;
            }

            // Transform plotly_config to recharts format
            if (comp.data_source?.plotly_config) {
                const transformed = plotlyToRecharts(
                    comp.data_source.plotly_config,
                    comp.component_type
                );
                if (transformed) {
                    configs[compId] = transformed;
                    // Only save for real DB components (numeric IDs)
                    const numId = Number(comp.component_id || comp.id);
                    if (!isNaN(numId) && numId > 0) {
                        toSave.push({ component_id: numId, recharts_config: transformed });
                    }
                }
            }
        }

        setRechartsConfigs(configs);

        // Auto-size charts that don't have a user-saved size
        setVizSizes(prev => {
            const updated = { ...prev };
            let changed = false;
            for (const comp of grouped.visualizations) {
                const id = String(comp.component_id || comp.id);
                if (updated[id]) continue; // user has saved size, don't override
                const cfg = configs[id];
                updated[id] = autoSize(comp.component_type, cfg);
                changed = true;
            }
            return changed ? updated : prev;
        });

        // Save transformed configs back to backend in a single batch call
        if (toSave.length > 0 && dashboardId) {
            dashboardAPI.batchSaveRechartsConfigs(Number(dashboardId), toSave)
                .then(() => console.log(`Saved recharts configs for ${toSave.length} components`))
                .catch((err) => console.warn('Failed to save recharts configs:', err));
        }
    }, [grouped?.visualizations, dashboardId]);

    // ── Loading guard ─────────────────────────────────────────────────────────
    if (dashboardLoading) {
        return (
            <div className="flex justify-center py-12">
                <LoadingSpinner size="lg" />
            </div>
        );
    }

    // ── Derived lookup maps for rendering in order ────────────────────────────
    const kpiById = Object.fromEntries((grouped.kpis || []).map(c => [String(c.component_id || c.id), c]));
    const vizById = Object.fromEntries((grouped.visualizations || []).map(c => [String(c.component_id || c.id), c]));

    // ── Render ────────────────────────────────────────────────────────────────
    return (
        <div className="max-w-7xl mx-auto p-6 space-y-8">

            {/* ── Header ───────────────────────────────────────────────────── */}
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                    <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => router.back()}
                        className="h-9 w-9 p-0"
                    >
                        <ArrowLeft className="w-4 h-4 text-black hover:text-white" />
                    </Button>
                    <LayoutDashboard className="w-8 h-8 text-[#5b9fe3]" />
                    <div>
                        <h2 className="text-gray-900 text-2xl font-bold">{selectedDashboard.name}</h2>
                        <p
                            className="text-gray-500 mt-1 cursor-pointer hover:text-gray-700 transition-colors max-w-md"
                            onClick={() => setIsExpanded(!isExpanded)}
                            title={isExpanded ? "Click to minimize" : "Click to expand"}
                        >
                            {isExpanded
                                ? selectedDashboard.description
                                : truncateText(selectedDashboard.description)
                            }
                        </p>
                        {selectedDashboard.updated_at && (
                            <p className="text-xs text-gray-400 mt-1 flex items-center gap-1">
                                <Clock className="w-3 h-3" />
                                Last Updated: {new Date(selectedDashboard.updated_at).toLocaleString()}
                            </p>
                        )}
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {/* Edit / Editing toggle */}
                    <Button
                        onClick={() => {
                            setIsEditing(prev => {
                                if (prev) setDeletedIds(new Set()); // clear marks on exit
                                return !prev;
                            });
                        }}
                        className={
                            isEditing
                                ? "bg-amber-500 hover:bg-amber-600 w-[140px] text-white font-semibold"
                                : "bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] w-[140px] text-gray-100 font-semibold"
                        }
                    >
                        <Edit className="h-4 w-4 mr-2" />
                        {isEditing ? 'Editing…' : 'Edit'}
                    </Button>
                    {isEditing && (layoutDirty || deletedIds.size > 0) && (
                        <Button
                            onClick={handleSaveLayout}
                            disabled={savingLayout}
                            className={deletedIds.size > 0
                                ? "bg-red-500 hover:bg-red-600 w-[180px] text-white font-semibold"
                                : "bg-[#6abb49] hover:bg-[#5aa939] w-[160px] text-white font-semibold"
                            }
                        >
                            <Save className="h-4 w-4 mr-2" />
                            {savingLayout
                                ? 'Saving…'
                                : deletedIds.size > 0
                                    ? `Save (${deletedIds.size} to delete)`
                                    : 'Save Layout'}
                        </Button>
                    )}
                    <Button
                        onClick={handleRefresh}
                        disabled={isRefreshing}
                        className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] w-[140px] text-gray-100 font-semibold disabled:opacity-60"
                    >
                        <RefreshCw className={`w-4 h-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
                        {isRefreshing ? 'Refreshing...' : 'Refresh'}
                    </Button>
                    <Button
                        onClick={() => setChatPanelOpen(prev => !prev)}
                        className={
                            chatPanelOpen
                                ? "bg-[#5b9fe3] hover:bg-[#4a8ed2] w-[140px] text-white font-semibold"
                                : "bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] w-[140px] text-gray-100 font-semibold"
                        }
                    >
                        <MessageSquare className="w-4 h-4 mr-2" />
                        AI Chat
                    </Button>
                    <Button
                        variant="outline"
                        onClick={() => handleDeleteDashboard(selectedDashboard.id, selectedDashboard.name)}
                        className="bg-white border-red-600 text-red-400 hover:bg-red-500 hover:text-white font-semibold"
                    >
                        <Trash2 className="h-4 w-4 mr-2" />
                        Delete
                    </Button>
                </div>
            </div>

            {/* ── Edit mode banner ─────────────────────────────────────────── */}
            {isEditing && (
                <div className="flex items-center gap-2 bg-amber-50 border border-amber-300 rounded-xl px-4 py-2.5 text-amber-700 text-sm shadow-sm" style={{ borderLeft: '4px solid #f59e0b' }}>
                    <GripVertical className="w-4 h-4 flex-shrink-0" />
                    <span>
                        Edit mode — drag cards to reorder. Use the
                        <Maximize2 className="w-3.5 h-3.5 inline mx-1" />
                        menu or drag the bottom-right corner grip to resize charts. Click the
                        <Trash2 className="w-3.5 h-3.5 inline mx-1 text-red-500" />
                        button on any card to mark it for deletion. Click <strong>Save</strong> to apply changes.
                    </span>
                </div>
            )}

            {/* ── Dashboard sections ────────────────────────────────────────── */}
            <div className="space-y-6">
                <div className="flex flex-col space-y-6">

                    {/* ── KPIs ─────────────────────────────────────────────── */}
                    <div>
                        <Card
                            className={`border-[#5b9fe3]/40 bg-white transition-colors duration-300 shadow-md ${isEditing ? 'bg-blue-50' : ''}`}
                            style={{ boxShadow: isEditing ? '0 4px 16px rgba(91,159,227,0.15)' : '0 2px 12px rgba(91,159,227,0.10)' }}
                        >
                            <CardHeader className="border-b border-[#5b9fe3]/20 pb-4 bg-gradient-to-r from-[#e0eefb]/60 to-transparent rounded-t-lg">
                                <CardTitle className="text-[#3a7fc4] font-bold tracking-wide uppercase text-sm">KPIs</CardTitle>
                            </CardHeader>
                            <CardContent>
                                {kpiOrder.length > 0
                                    ? (
                                        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
                                            {kpiOrder.map((id, kpiIndex) => {
                                                const component = kpiById[id];
                                                if (!component) return null;
                                                const kpiColor = KPI_COLORS[kpiIndex % KPI_COLORS.length];
                                                const isDropTarget = isEditing && dragOverId === `kpi-${id}`;
                                                const isMarkedForDeletion = deletedIds.has(id);
                                                return (
                                                    <div
                                                        key={id}
                                                        draggable={isEditing && !isMarkedForDeletion}
                                                        onDragStart={(e) => {
                                                            e.dataTransfer.setData('kpi-id', id);
                                                            e.dataTransfer.effectAllowed = 'move';
                                                        }}
                                                        onDragOver={(e) => {
                                                            e.preventDefault();
                                                            e.dataTransfer.dropEffect = 'move';
                                                            setDragOverId(`kpi-${id}`);
                                                        }}
                                                        onDragLeave={() => setDragOverId(null)}
                                                        onDrop={(e) => {
                                                            e.preventDefault();
                                                            const fromId = e.dataTransfer.getData('kpi-id');
                                                            if (!fromId || fromId === id) { setDragOverId(null); return; }
                                                            setKpiOrder(prev => {
                                                                const next = reorder(prev, fromId, id);
                                                                logAndSavePositionChange('kpi', fromId, next);
                                                                return next;
                                                            });
                                                            setLayoutDirty(true);
                                                            setDragOverId(null);
                                                        }}
                                                        className={[
                                                            'relative rounded-xl transition-all duration-150',
                                                            isEditing && !isMarkedForDeletion ? 'cursor-grab active:cursor-grabbing' : '',
                                                            isEditing ? 'ring-1 ring-dashed ring-[#6abb49]' : '',
                                                            isDropTarget ? 'ring-2 ring-[#6abb49] ring-offset-2 scale-[1.02]' : '',
                                                            isMarkedForDeletion ? 'opacity-40 ring-2 ring-red-400 ring-dashed' : '',
                                                        ].join(' ')}
                                                    >
                                                        {/* Delete toggle button — edit mode only */}
                                                        {isEditing && (
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); toggleDeleteComponent(id); }}
                                                                className={[
                                                                    'absolute -top-2 -right-2 z-10 w-6 h-6 rounded-full flex items-center justify-center shadow-md transition-colors',
                                                                    isMarkedForDeletion
                                                                        ? 'bg-amber-500 hover:bg-amber-600 text-white'
                                                                        : 'bg-red-500 hover:bg-red-600 text-white',
                                                                ].join(' ')}
                                                                title={isMarkedForDeletion ? 'Undo delete' : 'Mark for deletion'}
                                                            >
                                                                {isMarkedForDeletion
                                                                    ? <span className="text-xs font-bold">&#8635;</span>
                                                                    : <Trash2 className="w-3 h-3" />
                                                                }
                                                            </button>
                                                        )}
                                                        <Card
                                                            className="bg-white border h-full overflow-hidden shadow-sm hover:shadow-md transition-shadow duration-200"
                                                            style={{ borderColor: kpiColor.accent + '4D', boxShadow: `0 2px 8px ${kpiColor.accent}1F` }}
                                                        >
                                                            <CardContent className="p-0 h-full">
                                                                <div className="flex h-full">
                                                                    {/* Left accent bar */}
                                                                    <div
                                                                        className="w-1.5 flex-shrink-0 rounded-l-xl"
                                                                        style={{ background: kpiColor.accent }}
                                                                    />
                                                                    {/* Body */}
                                                                    <div className="flex flex-col justify-between flex-1 p-4">
                                                                        {/* Top row: label + pip */}
                                                                        <div className="flex items-start justify-between gap-2">
                                                                            <div>
                                                                                <div className="text-xs font-semibold text-[#3a7fc4] uppercase tracking-wider mb-0.5">
                                                                                    KPI
                                                                                </div>
                                                                                <div className="text-sm font-medium text-gray-700 leading-tight">
                                                                                    {component.title || `KPI ${id}`}
                                                                                </div>
                                                                            </div>
                                                                            <div className="w-2 h-2 rounded-full mt-1 flex-shrink-0" style={{ backgroundColor: kpiColor.accent }} />
                                                                        </div>
                                                                        {/* Bottom row: value + source */}
                                                                        <div className="mt-3">
                                                                            <div className="text-2xl font-bold leading-none tracking-tight" style={{ color: kpiColor.accent }}>
                                                                                {(() => {
                                                                                    const kpi = component.data_source?.kpi_data;
                                                                                    const display = kpi?.calculated_value != null
                                                                                        ? formatValue(kpi.calculated_value, { type: kpi?.visualization_type, unit: kpi?.unit })
                                                                                        : (kpi?.value_formatted ?? 'N/A');
                                                                                    console.log(`[KPI] "${component.title}" | unit=${kpi?.unit} | calc=${kpi?.calculated_value} | formatted=${display}`);
                                                                                    return display;
                                                                                })()}
                                                                            </div>
                                                                            <div className="text-xs text-[#5b9fe3] mt-1">
                                                                                {component.config?.kpi_id !== undefined
                                                                                    ? `Source id ${component.config.kpi_id}`
                                                                                    : ''}
                                                                            </div>
                                                                        </div>
                                                                    </div>
                                                                </div>
                                                            </CardContent>
                                                        </Card>
                                                    </div>
                                                );
                                            })}
                                        </div>
                                    ) : (
                                        <div className="text-center py-8">
                                            <p className="text-gray-400 text-sm">No KPIs found</p>
                                            <p className="text-[#5b9fe3]/60 text-xs mt-1">Add components to this dashboard to get started.</p>
                                        </div>
                                    )}
                            </CardContent>
                        </Card>
                    </div>

                    {/* ── Visualisations ────────────────────────────────────── */}
                    <div>
                        <Card
                            className={`border-[#5b9fe3]/40 bg-white transition-colors duration-300 shadow-md ${isEditing ? 'bg-blue-50' : ''}`}
                            style={{ boxShadow: isEditing ? '0 4px 16px rgba(91,159,227,0.15)' : '0 2px 12px rgba(91,159,227,0.10)' }}
                        >
                            <CardHeader className="border-b border-[#5b9fe3]/20 pb-4 bg-gradient-to-r from-[#e0eefb]/60 to-transparent rounded-t-lg">
                                <CardTitle className="text-[#3a7fc4] font-bold tracking-wide uppercase text-sm">Visualisations</CardTitle>
                            </CardHeader>
                            <CardContent>
                                {vizOrder.length > 0
                                    ? (
                                        // grid-flow-dense lets smaller cards fill gaps left by wide/tall ones.
                                        // auto-rows fixes each row at ROW_PX so row-span-2 genuinely doubles the height.
                                        <div ref={vizGridRef} className="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:grid-flow-dense" style={{ gridAutoRows: ROW_PX }}>
                                            {vizOrder.map((id, vizIndex) => {
                                                const component = vizById[id];
                                                if (!component) return null;
                                                const vizColor = VIZ_COLORS[vizIndex % VIZ_COLORS.length];
                                                const baseSizeKey = vizSizes[id] ?? 'sm';
                                                // While drag-resizing, show the preview size
                                                const sizeKey = (resizePreview && resizePreview.id === id)
                                                    ? resizePreview.sizeKey
                                                    : baseSizeKey;
                                                const sizeClasses = getSizeClasses(sizeKey);
                                                const chartHeight = getChartHeight(sizeKey);
                                                const isResizing = resizePreview && resizePreview.id === id;
                                                const isDropTarget = isEditing && dragOverId === `viz-${id}`;
                                                const isMarkedForDeletion = deletedIds.has(id);
                                                return (
                                                    <div
                                                        key={id}
                                                        draggable={isEditing && !isResizing && !isMarkedForDeletion}
                                                        onDragStart={(e) => {
                                                            if (isResizing) { e.preventDefault(); return; }
                                                            e.dataTransfer.setData('viz-id', id);
                                                            e.dataTransfer.effectAllowed = 'move';
                                                        }}
                                                        onDragOver={(e) => {
                                                            e.preventDefault();
                                                            e.dataTransfer.dropEffect = 'move';
                                                            setDragOverId(`viz-${id}`);
                                                        }}
                                                        onDragLeave={() => setDragOverId(null)}
                                                        onDrop={(e) => {
                                                            e.preventDefault();
                                                            const fromId = e.dataTransfer.getData('viz-id');
                                                            if (!fromId || fromId === id) { setDragOverId(null); return; }
                                                            setVizOrder(prev => {
                                                                const next = reorder(prev, fromId, id);
                                                                logAndSavePositionChange('viz', fromId, next);
                                                                return next;
                                                            });
                                                            setLayoutDirty(true);
                                                            setDragOverId(null);
                                                        }}
                                                        className={[
                                                            sizeClasses,
                                                            'relative transition-all duration-150',
                                                            isEditing && !isResizing && !isMarkedForDeletion ? 'cursor-grab active:cursor-grabbing' : '',
                                                            isEditing && !isMarkedForDeletion ? 'ring-1 ring-dashed ring-[#6abb49] rounded-xl' : '',
                                                            isDropTarget ? 'ring-2 ring-[#6abb49] ring-offset-2 scale-[1.01]' : '',
                                                            isResizing ? 'ring-2 ring-[#5b9fe3] ring-offset-1 rounded-xl' : '',
                                                            isMarkedForDeletion ? 'opacity-40 ring-2 ring-red-400 ring-dashed rounded-xl' : '',
                                                        ].join(' ')}
                                                    >
                                                        {/* Delete toggle button — edit mode only */}
                                                        {isEditing && (
                                                            <button
                                                                onClick={(e) => { e.stopPropagation(); toggleDeleteComponent(id); }}
                                                                className={[
                                                                    'absolute -top-2 -right-2 z-10 w-7 h-7 rounded-full flex items-center justify-center shadow-md transition-colors',
                                                                    isMarkedForDeletion
                                                                        ? 'bg-amber-500 hover:bg-amber-600 text-white'
                                                                        : 'bg-red-500 hover:bg-red-600 text-white',
                                                                ].join(' ')}
                                                                title={isMarkedForDeletion ? 'Undo delete' : 'Mark for deletion'}
                                                            >
                                                                {isMarkedForDeletion
                                                                    ? <span className="text-xs font-bold">&#8635;</span>
                                                                    : <Trash2 className="w-3.5 h-3.5" />
                                                                }
                                                            </button>
                                                        )}
                                                        <Card
                                                            className="bg-white border h-full overflow-hidden shadow-md"
                                                            style={{ borderColor: vizColor.icon + '4D', boxShadow: `0 4px 16px ${vizColor.icon}1A` }}
                                                        >
                                                            <CardContent className="p-0">
                                                                {/* Chart card header */}
                                                                <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: vizColor.icon + '33', background: `linear-gradient(to right, ${vizColor.bg}B3, transparent)` }}>
                                                                    <div className="flex items-center space-x-2">
                                                                        <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0" style={{ backgroundColor: vizColor.bg }}>
                                                                            {getComponentIcon(component.component_type, vizColor.icon)}
                                                                        </div>
                                                                        <h3 className="font-semibold text-gray-800 text-base">
                                                                            {component.title || `Viz ${id}`}
                                                                        </h3>
                                                                    </div>
                                                                    <div className="flex items-center gap-2">
                                                                        <span className="text-xs font-medium px-2 py-0.5 rounded-full capitalize" style={{ color: vizColor.text, backgroundColor: vizColor.bg }}>
                                                                            {component.component_type}
                                                                        </span>
                                                                        {/* Resize dropdown — edit mode only */}
                                                                        {isEditing && (
                                                                            <div className="relative" ref={openResizeMenu === id ? resizeMenuRef : null}>
                                                                                <button
                                                                                    onClick={() => setOpenResizeMenu(
                                                                                        openResizeMenu === id ? null : id
                                                                                    )}
                                                                                    className="p-1 rounded-lg hover:bg-[#e0eefb] transition-colors"
                                                                                    title="Resize chart"
                                                                                >
                                                                                    <Maximize2 className="w-4 h-4 text-[#5b9fe3]" />
                                                                                </button>
                                                                                {openResizeMenu === id && (
                                                                                    <div className="absolute right-0 top-7 z-20 bg-white border border-[#5b9fe3]/30 rounded-xl shadow-lg p-1 min-w-[140px]">
                                                                                        {SIZE_OPTIONS.map(({ key, label }) => (
                                                                                            <button
                                                                                                key={key}
                                                                                                onClick={() => {
                                                                                                    setVizSizes(prev => ({ ...prev, [id]: key }));
                                                                                                    setOpenResizeMenu(null);
                                                                                                    logAndSaveResize(id, key);
                                                                                                    setLayoutDirty(true);
                                                                                                }}
                                                                                                className={[
                                                                                                    'w-full text-left px-3 py-1.5 text-sm rounded-lg transition-colors',
                                                                                                    sizeKey === key
                                                                                                        ? 'bg-[#e8f5e1] text-[#4a8a31] font-semibold'
                                                                                                        : 'text-gray-700 hover:bg-[#e0eefb]'
                                                                                                ].join(' ')}
                                                                                            >
                                                                                                {label}
                                                                                            </button>
                                                                                        ))}
                                                                                    </div>
                                                                                )}
                                                                            </div>
                                                                        )}
                                                                    </div>
                                                                </div>
                                                                {/* Chart body */}
                                                                <div className="card-body-fixed p-4">
                                                                    {renderComponentContent(component, chartHeight)}
                                                                </div>
                                                            </CardContent>
                                                        </Card>
                                                        {/* ── Drag-to-resize handle (edit mode only) ── */}
                                                        {isEditing && (
                                                            <>
                                                                <div
                                                                    onMouseDown={(e) => handleResizeStart(e, id, baseSizeKey)}
                                                                    className="absolute bottom-0 right-0 w-6 h-6 cursor-se-resize z-10 group"
                                                                    title="Drag to resize"
                                                                    draggable={false}
                                                                >
                                                                    {/* Three diagonal lines — standard resize grip */}
                                                                    <svg viewBox="0 0 24 24" className="w-full h-full text-[#5b9fe3] opacity-60 group-hover:opacity-100 transition-opacity">
                                                                        <line x1="20" y1="4" x2="4" y2="20" stroke="currentColor" strokeWidth="1.5" />
                                                                        <line x1="20" y1="10" x2="10" y2="20" stroke="currentColor" strokeWidth="1.5" />
                                                                        <line x1="20" y1="16" x2="16" y2="20" stroke="currentColor" strokeWidth="1.5" />
                                                                    </svg>
                                                                </div>
                                                                {/* Size badge during drag */}
                                                                {isResizing && (
                                                                    <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-20 pointer-events-none">
                                                                        <span className="bg-[#5b9fe3] text-white text-sm font-bold px-3 py-1.5 rounded-lg shadow-lg">
                                                                            {SIZE_LABELS[resizePreview.sizeKey]}
                                                                        </span>
                                                                    </div>
                                                                )}
                                                            </>
                                                        )}
                                                    </div>
                                                );
                                            })}
                                        </div>
                                    ) : (
                                        <div className="text-center py-8">
                                            <p className="text-gray-400 text-sm">No visualisations found</p>
                                            <p className="text-[#5b9fe3]/60 text-xs mt-1">Add components to this dashboard to get started.</p>
                                        </div>
                                    )}
                            </CardContent>
                        </Card>
                    </div>

                    {/* ── Key Insights ──────────────────────────────────────── */}
                    <div>
                        <Card
                            className={`border-[#5b9fe3]/40 bg-white transition-colors duration-300 shadow-md ${isEditing ? 'bg-blue-50' : ''}`}
                            style={{ boxShadow: isEditing ? '0 4px 16px rgba(91,159,227,0.15)' : '0 2px 12px rgba(91,159,227,0.10)' }}
                        >
                            <CardHeader className="border-b border-[#5b9fe3]/20 pb-4 bg-gradient-to-r from-[#e0eefb]/60 to-transparent rounded-t-lg">
                                <CardTitle className="text-[#3a7fc4] font-bold tracking-wide uppercase text-sm">Key Insights</CardTitle>
                            </CardHeader>
                            <CardContent>
                                {grouped.insights?.length
                                    ? (
                                        <ol className="list-none space-y-3 py-4 px-2">
                                            {grouped.insights.map((insight, idx) => {
                                                const text = typeof insight === 'string'
                                                    ? insight
                                                    : (insight.business_context || insight.title || '');
                                                return (
                                                    <li key={idx} className="flex gap-3 text-sm text-gray-700 leading-relaxed">
                                                        <span className="flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold text-white"
                                                            style={{ background: 'linear-gradient(135deg, #5b9fe3 0%, #3a7fc4 100%)' }}>
                                                            {idx + 1}
                                                        </span>
                                                        <span>{text}</span>
                                                    </li>
                                                );
                                            })}
                                        </ol>
                                    ) : (
                                        <div className="text-center py-8">
                                            <p className="text-gray-400 text-sm">No insights found</p>
                                            <p className="text-[#5b9fe3]/60 text-xs mt-1">Add components to this dashboard to get started.</p>
                                        </div>
                                    )}
                            </CardContent>
                        </Card>
                    </div>

                </div>
            </div>

            {/* AI Chat Edit Panel */}
            <ChatEditPanel
                dashboardId={dashboardId}
                isOpen={chatPanelOpen}
                onClose={() => setChatPanelOpen(false)}
                onDashboardUpdated={handleRefresh}
            />
        </div>
    );
};

export default DashboardView;
