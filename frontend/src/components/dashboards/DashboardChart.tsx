// src/components/dashboards/DashboardChart.tsx
// Renders dashboard charts using Recharts with Power BI-style formatting.
'use client';

import { useMemo } from 'react';
import {
  BarChart, Bar,
  LineChart, Line,
  PieChart, Pie,
  AreaChart, Area,
  ScatterChart, Scatter,
  XAxis, YAxis,
  CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, Cell, LabelList,
} from 'recharts';
import type { RechartsConfig } from '@/lib/utils/plotly-to-recharts';
import { detectDateGranularity, formatDateLabel, formatFullDate } from '@/lib/utils/date-formatting';

const COLORS = [
  '#0088FE', '#00C49F', '#FFBB28', '#FF8042',
  '#8884D8', '#82CA9D', '#FFC658', '#FF6B9D',
  '#A4DE6C', '#D0ED57', '#FA8072', '#20B2AA',
];

/** Truncate a label to maxLen characters, adding ellipsis when cut. */
function truncateLabel(label: unknown, maxLen: number): string {
  const str = String(label ?? '');
  if (str.length <= maxLen) return str;
  return str.slice(0, maxLen - 1) + '\u2026';
}

/** Format large numbers compactly: 1234567 → "1.23M", 45000 → "45K". */
function formatCompactNumber(v: number, unit?: string): string {
  const abs = Math.abs(v);
  let num: string;
  if (abs >= 1e9) num = (v / 1e9).toFixed(2).replace(/\.?0+$/, '') + 'B';
  else if (abs >= 1e6) num = (v / 1e6).toFixed(2).replace(/\.?0+$/, '') + 'M';
  else if (abs >= 1e3) num = (v / 1e3).toFixed(1).replace(/\.?0+$/, '') + 'K';
  else if (Number.isInteger(v)) num = v.toLocaleString();
  else num = v.toFixed(1);

  if (!unit) return num;
  const u = unit.toUpperCase();
  if (u === '%' || unit === '%') return num + '%';
  if (u === 'AED' || u === 'USD' || u === 'EUR' || u === '$') return u + ' ' + num;
  return num;
}

/** SVG tick component that word-wraps labels into multiple lines (max 3). */
function MultiLineXTick({ x, y, payload, maxChars = 10 }: any) {
  const text = String(payload?.value ?? '');
  const words = text.split(/\s+/);
  const lines: string[] = [];
  let current = '';
  for (const word of words) {
    const test = current ? `${current} ${word}` : word;
    if (test.length <= maxChars) {
      current = test;
    } else {
      if (current) lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  if (lines.length > 3) lines.length = 3;
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].length > maxChars) {
      lines[i] = lines[i].slice(0, maxChars - 1) + '\u2026';
    }
  }
  return (
    <g transform={`translate(${x},${y})`}>
      <text textAnchor="middle" fontSize={11} fill="#666">
        {lines.map((line, i) => (
          <tspan key={i} x={0} dy={i === 0 ? 12 : 13}>
            {line}
          </tspan>
        ))}
      </text>
    </g>
  );
}

/** SVG tick component that renders text at -40 degrees — prevents overlap on crowded axes. */
function AngledTick({ x, y, payload, maxLen = 14 }: any) {
  const text = truncateLabel(payload?.value ?? '', maxLen);
  return (
    <g transform={`translate(${x},${y})`}>
      <text
        x={0} y={0} dy={8}
        textAnchor="end"
        fontSize={11}
        fill="#666"
        transform="rotate(-40)"
      >
        {text}
      </text>
    </g>
  );
}

/** Compute max chars per line for X-axis labels based on category count. */
function computeMaxCharsPerLine(dataCount: number): number {
  return Math.max(4, Math.floor(500 / Math.max(dataCount, 1) / 6.5));
}

/** Compute the bottom margin needed for multi-line X-axis labels. */
function computeBottomMargin(data: any[], xDataKey: string, maxChars: number): number {
  let maxLines = 1;
  for (const d of data) {
    const text = String(d?.[xDataKey] ?? '');
    const words = text.split(/\s+/);
    let lines = 1, currentLen = 0;
    for (const word of words) {
      if (currentLen === 0) { currentLen = word.length; }
      else if (currentLen + 1 + word.length <= maxChars) { currentLen += 1 + word.length; }
      else { lines++; currentLen = word.length; }
    }
    maxLines = Math.max(maxLines, Math.min(lines, 3));
  }
  return maxLines * 14 + 10;
}

/**
 * Determine the best XAxis tick strategy based on data characteristics.
 * Returns: { tick, interval, bottomMargin } to spread across XAxis + chart margin.
 */
function getXAxisStrategy(dataCount: number, isDateData: boolean, xDataKey: string, data: any[]) {
  // Date data — always use angled ticks (short labels like "Jan 2024")
  if (isDateData) {
    return {
      tick: <AngledTick maxLen={12} />,
      interval: dataCount <= 15 ? 0 : Math.ceil(dataCount / 12) - 1,
      bottomMargin: 55,
    };
  }
  // Category data with few items — multi-line wrapping works fine
  if (dataCount <= 8) {
    const maxChars = computeMaxCharsPerLine(dataCount);
    return {
      tick: <MultiLineXTick maxChars={maxChars} />,
      interval: 0,
      bottomMargin: computeBottomMargin(data, xDataKey, maxChars),
    };
  }
  // Category data with many items — angled + truncated to avoid overlap
  return {
    tick: <AngledTick maxLen={16} />,
    interval: dataCount <= 20 ? 0 : Math.ceil(dataCount / 16) - 1,
    bottomMargin: 65,
  };
}

/** Format a numeric value with locale-aware thousand separators. */
function fmtValue(v: unknown, unit?: string): string {
  const str = typeof v === 'number' ? v.toLocaleString() : String(v ?? '');
  if (!unit) return str;
  const u = unit.toUpperCase();
  if (u === '%' || unit === '%') return str + '%';
  if (u === 'AED' || u === 'USD' || u === 'EUR' || u === '$') return u + ' ' + str;
  return str;
}

/** Custom tooltip that shows the full (non-truncated) label. */
function FullLabelTooltip({ active, payload, label, unit }: any) {
  if (!active || !payload?.length) return null;
  const rawLabel = payload[0]?.payload?._rawLabel;
  const displayLabel = rawLabel ? formatFullDate(rawLabel) : String(label ?? '');
  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-lg px-3 py-2 text-sm max-w-xs">
      <p className="font-semibold text-gray-800 mb-1">{displayLabel}</p>
      {payload.map((entry: any, i: number) => (
        <p key={i} style={{ color: entry.color || '#333' }}>
          {entry.name}: {fmtValue(entry.value, unit)}
        </p>
      ))}
    </div>
  );
}

/** Custom pie tooltip showing full label + value + percentage. */
function PieTooltip({ active, payload, unit }: any) {
  if (!active || !payload?.length) return null;
  const entry = payload[0];
  const pct = entry.percent != null ? ` (${(entry.percent * 100).toFixed(1)}%)` : '';
  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-lg px-3 py-2 text-sm max-w-xs">
      <p className="font-semibold text-gray-800">{String(entry.name ?? '')}</p>
      <p style={{ color: entry.payload?.fill || entry.color || '#333' }}>
        {fmtValue(entry.value, unit)}{pct}
      </p>
    </div>
  );
}

const LEGEND_PROPS = {
  verticalAlign: 'top' as const,
  align: 'left' as const,
  iconType: 'circle' as const,
  iconSize: 8,
  wrapperStyle: { fontSize: 12, paddingBottom: 8 },
};

interface DashboardChartProps {
  rechartsConfig: RechartsConfig;
  height?: number;
}

export default function DashboardChart({ rechartsConfig, height = 300 }: DashboardChartProps) {
  if (!rechartsConfig) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        No chart configuration
      </div>
    );
  }

  const { chart_type, data, series = [], config = {} as any } = rechartsConfig;
  const unit = config?.unit;
  console.log(`[Chart] type=${chart_type} | unit=${unit} | y_label=${config?.y_label}`);
  const showLegend = series.length > 1;

  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        No data available
      </div>
    );
  }

  const xDataKey = config?.x_dataKey || 'label';

  // Pre-process date labels: detect ISO dates and format them cleanly
  const { processedData, isDateData } = useMemo(() => {
    if (!data || data.length === 0) return { processedData: data, isDateData: false };
    const labels = data.map((d: any) => String(d?.[xDataKey] ?? ''));
    const { isDate, granularity } = detectDateGranularity(labels);
    if (!isDate) return { processedData: data, isDateData: false };
    return {
      processedData: data.map((d: any) => ({
        ...d,
        _rawLabel: d[xDataKey],
        [xDataKey]: formatDateLabel(String(d[xDataKey] ?? ''), granularity),
      })),
      isDateData: true,
    };
  }, [data, xDataKey]);

  const xAxisStrategy = getXAxisStrategy(processedData.length, isDateData, xDataKey, processedData);
  const chartMargin = { left: 10, right: 10, top: 5, bottom: xAxisStrategy.bottomMargin };
  const showValueLabels = processedData.length <= 15;

  switch (chart_type) {
    case 'pie':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <PieChart>
            <Pie
              data={processedData}
              dataKey="value"
              nameKey="label"
              cx="50%"
              cy="50%"
              outerRadius={Math.min(height * 0.35, 120)}
              label={({ label, percent }) =>
                `${truncateLabel(label, 18)} (${(percent * 100).toFixed(0)}%)`
              }
              labelLine={true}
            >
              {processedData.map((_entry, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip content={<PieTooltip unit={unit} />} />
          </PieChart>
        </ResponsiveContainer>
      );

    case 'horizontal_bar':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={processedData} layout="vertical" margin={{ left: 20, right: 30, top: 5, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} vertical={true} />
            <XAxis type="number" tickFormatter={(v) => formatCompactNumber(v, unit)} />
            <YAxis
              dataKey={xDataKey}
              type="category"
              width={100}
              tick={{ fontSize: 11 }}
              tickFormatter={(v) => truncateLabel(v, 15)}
            />
            <Tooltip content={<FullLabelTooltip unit={unit} />} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            {series.map((s) => (
              <Bar
                key={s.dataKey}
                dataKey={s.dataKey}
                name={s.name}
                fill={s.color}
                stackId={config.stacked ? 'stack' : undefined}
              >
                {showValueLabels && (
                  <LabelList
                    dataKey={s.dataKey}
                    position="right"
                    formatter={(v: number) => formatCompactNumber(v, unit)}
                    fontSize={10}
                    fill="#555"
                  />
                )}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      );

    case 'bar':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={processedData} margin={chartMargin}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey={xDataKey}
              tick={xAxisStrategy.tick}
              interval={xAxisStrategy.interval}
            />
            <YAxis tickFormatter={(v) => formatCompactNumber(v, unit)} />
            <Tooltip content={<FullLabelTooltip unit={unit} />} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            {series.map((s) => (
              <Bar
                key={s.dataKey}
                dataKey={s.dataKey}
                name={s.name}
                fill={s.color}
                stackId={config.stacked ? 'stack' : undefined}
              >
                {showValueLabels && (
                  <LabelList
                    dataKey={s.dataKey}
                    position="top"
                    formatter={(v: number) => formatCompactNumber(v, unit)}
                    fontSize={10}
                    fill="#555"
                  />
                )}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      );

    case 'line':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={processedData} margin={chartMargin}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey={xDataKey}
              tick={xAxisStrategy.tick}
              interval={xAxisStrategy.interval}
            />
            <YAxis tickFormatter={(v) => formatCompactNumber(v, unit)} />
            <Tooltip content={<FullLabelTooltip unit={unit} />} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            {series.map((s) => (
              <Line
                key={s.dataKey}
                type="monotone"
                dataKey={s.dataKey}
                name={s.name}
                stroke={s.color}
                strokeWidth={2}
                dot={{ r: 3 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      );

    case 'area':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={processedData} margin={chartMargin}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey={xDataKey}
              tick={xAxisStrategy.tick}
              interval={xAxisStrategy.interval}
            />
            <YAxis tickFormatter={(v) => formatCompactNumber(v, unit)} />
            <Tooltip content={<FullLabelTooltip unit={unit} />} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            {series.map((s) => (
              <Area
                key={s.dataKey}
                type="monotone"
                dataKey={s.dataKey}
                name={s.name}
                stroke={s.color}
                fill={s.color}
                fillOpacity={0.3}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      );

    case 'scatter':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <ScatterChart margin={chartMargin}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey={xDataKey}
              name={config.x_label || 'X'}
              tick={xAxisStrategy.tick}
              interval={xAxisStrategy.interval}
            />
            <YAxis
              dataKey={series[0]?.dataKey || 'value'}
              name={config.y_label || 'Y'}
              tickFormatter={(v) => formatCompactNumber(v, unit)}
            />
            <Tooltip content={<FullLabelTooltip unit={unit} />} cursor={{ strokeDasharray: '3 3' }} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            <Scatter
              name={series[0]?.name || 'Data'}
              data={processedData}
              fill={series[0]?.color || COLORS[0]}
            />
          </ScatterChart>
        </ResponsiveContainer>
      );

    default:
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={processedData} margin={chartMargin}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey={xDataKey}
              tick={xAxisStrategy.tick}
              interval={xAxisStrategy.interval}
            />
            <YAxis tickFormatter={(v) => formatCompactNumber(v, unit)} />
            <Tooltip content={<FullLabelTooltip unit={unit} />} />
            {showLegend && <Legend {...LEGEND_PROPS} />}
            {series.map((s) => (
              <Bar key={s.dataKey} dataKey={s.dataKey} name={s.name} fill={s.color}>
                {showValueLabels && (
                  <LabelList
                    dataKey={s.dataKey}
                    position="top"
                    formatter={(v: number) => formatCompactNumber(v, unit)}
                    fontSize={10}
                    fill="#555"
                  />
                )}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      );
  }
}
