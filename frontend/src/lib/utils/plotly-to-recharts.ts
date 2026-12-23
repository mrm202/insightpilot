// src/lib/utils/plotly-to-recharts.ts
// Transforms Plotly chart config (backend format) into Recharts-compatible format.

interface PlotlyBinaryArray {
  dtype: string;
  bdata: string;
}

interface PlotlyTrace {
  type?: string;
  x?: any[] | PlotlyBinaryArray;
  y?: any[] | PlotlyBinaryArray;
  labels?: any[];
  values?: any[];
  name?: string;
  orientation?: string;
  mode?: string;
  marker?: { color?: string | string[] };
}

/** Decode Plotly binary-encoded arrays ({dtype, bdata}) into plain JS arrays. */
function decodePlotlyArray(val: any[] | PlotlyBinaryArray | undefined): any[] {
  if (!val) return [];
  if (Array.isArray(val)) return val;
  if (typeof val === 'object' && 'bdata' in val && 'dtype' in val) {
    try {
      const raw = atob(val.bdata);
      const bytes = new Uint8Array(raw.length);
      for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);

      const dtype = val.dtype;
      if (dtype === 'i1') return Array.from(new Int8Array(bytes.buffer));
      if (dtype === 'u1') return Array.from(new Uint8Array(bytes.buffer));
      if (dtype === 'i2') return Array.from(new Int16Array(bytes.buffer));
      if (dtype === 'u2') return Array.from(new Uint16Array(bytes.buffer));
      if (dtype === 'i4') return Array.from(new Int32Array(bytes.buffer));
      if (dtype === 'u4') return Array.from(new Uint32Array(bytes.buffer));
      if (dtype === 'f4') return Array.from(new Float32Array(bytes.buffer));
      if (dtype === 'f8') return Array.from(new Float64Array(bytes.buffer));
      // Unknown dtype – return raw bytes as numbers
      return Array.from(bytes);
    } catch {
      return [];
    }
  }
  return [];
}

interface PlotlyConfig {
  data?: PlotlyTrace[];
  layout?: {
    title?: string | { text?: string };
    xaxis?: { title?: string | { text?: string } };
    yaxis?: { title?: string | { text?: string } };
    barmode?: string;
  };
}

export interface RechartsDataPoint {
  label: string;
  [key: string]: string | number;
}

export interface RechartsSeries {
  dataKey: string;
  name: string;
  color: string;
}

export interface RechartsConfig {
  chart_type: string;
  data: RechartsDataPoint[];
  series: RechartsSeries[];
  config: {
    title?: string;
    x_label?: string;
    y_label?: string;
    x_dataKey: string;
    stacked?: boolean;
    unit?: string;
  };
}

const COLORS = [
  '#0088FE', '#00C49F', '#FFBB28', '#FF8042',
  '#8884D8', '#82CA9D', '#FFC658', '#FF6B9D',
  '#A4DE6C', '#D0ED57', '#FA8072', '#20B2AA',
];

function extractTitle(title: string | { text?: string } | undefined): string {
  if (!title) return '';
  if (typeof title === 'string') return title;
  return title.text || '';
}

/** Extract a unit hint from axis title text.
 *  Checks parenthesized suffix first: "Amount (AED)" → "AED"
 *  Then falls back to keyword detection: "Total Revenue" → "AED", "Percentage of Sales" → "%"
 */
function extractUnit(axisTitle: string): string | undefined {
  if (!axisTitle) return undefined;
  // 1. Parenthesized unit at end: "Amount (AED)", "Rate (%)"
  const parenMatch = axisTitle.match(/\(([^)]+)\)\s*$/);
  if (parenMatch) {
    const raw = parenMatch[1].trim();
    if (/^AED$/i.test(raw) || /^USD$/i.test(raw) || /^EUR$/i.test(raw) || raw === '$') return raw.toUpperCase();
    if (raw === '%' || /percent/i.test(raw)) return '%';
    return raw;
  }
  // 2. Keyword detection in the full title
  const t = axisTitle.toLowerCase();
  if (/\b(aed|usd|eur)\b/.test(t)) return t.match(/\b(aed|usd|eur)\b/)![1].toUpperCase();
  if (/\b(revenue|amount|cost|price|balance|payment|spend|fee|income|expense|salary|budget|profit|receivable|outstanding|credit.?limit|invoice.?value|ar\b)/.test(t)) return 'AED';
  if (/\b(percent|rate|ratio|proportion|share|pct)\b/.test(t) || t.includes('%')) return '%';
  return undefined;
}

function inferChartType(trace: PlotlyTrace, componentType?: string): string {
  // Use component_type hint from backend if available
  if (componentType) {
    const ct = componentType.toLowerCase();
    if (ct.includes('pie') || ct.includes('donut')) return 'pie';
    if (ct.includes('line')) return 'line';
    if (ct.includes('area')) return 'area';
    if (ct.includes('scatter')) return 'scatter';
    if (ct.includes('horizontal') || ct === 'horizontal_bar') return 'horizontal_bar';
    if (ct.includes('histogram')) return 'bar';
    if (ct.includes('bar')) return 'bar';
  }

  const t = (trace.type || '').toLowerCase();
  if (t === 'pie') return 'pie';
  if (t === 'scatter' && trace.mode?.includes('lines')) return 'line';
  if (t === 'scatter') return 'scatter';
  if (t === 'bar' && trace.orientation === 'h') return 'horizontal_bar';
  if (t === 'bar') return 'bar';
  if (t === 'histogram') return 'bar';
  return 'bar';
}

export function plotlyToRecharts(
  plotlyConfig: PlotlyConfig | null | undefined,
  componentType?: string
): RechartsConfig | null {
  if (!plotlyConfig || !plotlyConfig.data || plotlyConfig.data.length === 0) {
    return null;
  }

  const traces = plotlyConfig.data;
  const layout = plotlyConfig.layout || {};
  const firstTrace = traces[0];
  const chartType = inferChartType(firstTrace, componentType);

  const title = extractTitle(layout.title);
  const xLabel = extractTitle(layout.xaxis?.title);
  const yLabel = extractTitle(layout.yaxis?.title);
  const stacked = layout.barmode === 'stack' || layout.barmode === 'relative';
  const unit = extractUnit(yLabel) || extractUnit(xLabel);

  // --- Pie chart ---
  if (chartType === 'pie') {
    const labels = decodePlotlyArray(firstTrace.labels);
    const values = decodePlotlyArray(firstTrace.values);
    const data: RechartsDataPoint[] = labels.map((label: any, i: number) => ({
      label: String(label),
      value: Number(values[i]) || 0,
    }));
    return {
      chart_type: 'pie',
      data,
      series: [{ dataKey: 'value', name: 'Value', color: COLORS[0] }],
      config: { title, x_label: xLabel, y_label: yLabel, x_dataKey: 'label', unit },
    };
  }

  // --- Cartesian charts (bar, line, area, scatter, horizontal_bar) ---
  // Build a unified data array indexed by x-label with one key per trace
  const xLabelsSet = new Map<string, RechartsDataPoint>();
  const series: RechartsSeries[] = [];

  traces.forEach((trace, idx) => {
    const xs = decodePlotlyArray(trace.x);
    const ys = decodePlotlyArray(trace.y);
    const traceName = trace.name || (traces.length > 1 ? `Series ${idx + 1}` : 'value');
    // Make dataKey safe for Recharts (no dots/spaces)
    const dataKey = traceName.replace(/[^a-zA-Z0-9_]/g, '_');

    series.push({
      dataKey,
      name: traceName,
      color: COLORS[idx % COLORS.length],
    });

    // For horizontal bar the axes are swapped in Plotly (y = categories, x = values)
    const categories = chartType === 'horizontal_bar' ? ys : xs;
    const values = chartType === 'horizontal_bar' ? xs : ys;

    categories.forEach((cat: any, i: number) => {
      const key = String(cat);
      if (!xLabelsSet.has(key)) {
        xLabelsSet.set(key, { label: key });
      }
      const point = xLabelsSet.get(key)!;
      point[dataKey] = Number(values[i]) || 0;
    });
  });

  const data = Array.from(xLabelsSet.values());

  return {
    chart_type: chartType,
    data,
    series,
    config: {
      title,
      x_label: xLabel,
      y_label: yLabel,
      x_dataKey: 'label',
      stacked,
      unit,
    },
  };
}
