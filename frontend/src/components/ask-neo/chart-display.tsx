// src/components/ChartDisplay.tsx
import { useMemo } from "react";
import {
	BarChart,
	Bar,
	LineChart,
	Line,
	PieChart,
	Pie,
	AreaChart,
	Area,
	XAxis,
	YAxis,
	CartesianGrid,
	Tooltip,
	ResponsiveContainer,
	Cell,
	LabelList,
} from "recharts";
import { detectDateGranularity, formatDateLabel, formatFullDate } from "@/lib/utils/date-formatting";

const COLORS = [
	"#0088FE",
	"#00C49F",
	"#FFBB28",
	"#FF8042",
	"#8884D8",
	"#82CA9D",
	"#FFC658",
	"#FF6B9D",
];

/** Truncate a label to maxLen characters, adding ellipsis when cut. */
function truncateLabel(label: unknown, maxLen: number): string {
	const str = String(label ?? "");
	if (str.length <= maxLen) return str;
	return str.slice(0, maxLen - 1) + "\u2026";
}

/** Format large numbers compactly: 1234567 → "1.23M", 45000 → "45K". */
function formatCompactNumber(v: number): string {
	const abs = Math.abs(v);
	if (abs >= 1e9) return (v / 1e9).toFixed(2).replace(/\.?0+$/, "") + "B";
	if (abs >= 1e6) return (v / 1e6).toFixed(2).replace(/\.?0+$/, "") + "M";
	if (abs >= 1e3) return (v / 1e3).toFixed(1).replace(/\.?0+$/, "") + "K";
	if (Number.isInteger(v)) return v.toLocaleString();
	return v.toFixed(1);
}

/** SVG tick component that word-wraps labels into multiple lines (max 3). */
function MultiLineXTick({ x, y, payload, maxChars = 10 }: any) {
	const text = String(payload?.value ?? "");
	const words = text.split(/\s+/);
	const lines: string[] = [];
	let current = "";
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
			lines[i] = lines[i].slice(0, maxChars - 1) + "\u2026";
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
	const text = truncateLabel(payload?.value ?? "", maxLen);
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
function computeBottomMargin(data: any[], maxChars: number): number {
	let maxLines = 1;
	for (const d of data) {
		const text = String(d?.label ?? "");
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
 */
function getXAxisStrategy(dataCount: number, isDateData: boolean, data: any[]) {
	if (isDateData) {
		return {
			tick: <AngledTick maxLen={12} />,
			interval: dataCount <= 15 ? 0 : Math.ceil(dataCount / 12) - 1,
			bottomMargin: 55,
		};
	}
	if (dataCount <= 8) {
		const maxChars = computeMaxCharsPerLine(dataCount);
		return {
			tick: <MultiLineXTick maxChars={maxChars} />,
			interval: 0,
			bottomMargin: computeBottomMargin(data, maxChars),
		};
	}
	return {
		tick: <AngledTick maxLen={16} />,
		interval: dataCount <= 20 ? 0 : Math.ceil(dataCount / 16) - 1,
		bottomMargin: 65,
	};
}

/** Format a numeric value with locale-aware thousand separators. */
function fmtValue(v: unknown): string {
	if (typeof v === "number") return v.toLocaleString();
	return String(v ?? "");
}

/** Custom tooltip showing full (non-truncated) label. */
function FullLabelTooltip({ active, payload, label }: any) {
	if (!active || !payload?.length) return null;
	const rawLabel = payload[0]?.payload?._rawLabel;
	const displayLabel = rawLabel ? formatFullDate(rawLabel) : String(label ?? "");
	return (
		<div className="bg-white border border-gray-200 rounded-lg shadow-lg px-3 py-2 text-sm max-w-xs">
			<p className="font-semibold text-gray-800 mb-1">{displayLabel}</p>
			{payload.map((entry: any, i: number) => (
				<p key={i} style={{ color: entry.color || "#333" }}>
					{entry.name}: {fmtValue(entry.value)}
				</p>
			))}
		</div>
	);
}

/** Custom pie tooltip showing full label + value + percentage. */
function PieTooltip({ active, payload }: any) {
	if (!active || !payload?.length) return null;
	const entry = payload[0];
	const pct = entry.percent != null ? ` (${(entry.percent * 100).toFixed(1)}%)` : "";
	return (
		<div className="bg-white border border-gray-200 rounded-lg shadow-lg px-3 py-2 text-sm max-w-xs">
			<p className="font-semibold text-gray-800">{String(entry.name ?? "")}</p>
			<p style={{ color: entry.payload?.fill || entry.color || "#333" }}>
				{fmtValue(entry.value)}{pct}
			</p>
		</div>
	);
}

interface DataPoint {
	label: string;
	value: number;
	[key: string]: string | number;
}

interface ChartConfig {
	title?: string;
	x_label?: string;
	y_label?: string;
}

interface ChartData {
	chart_type: "bar" | "line" | "pie" | "area";
	data: DataPoint[];
	config?: ChartConfig;
}

interface ChartDisplayProps {
	chartData: ChartData | null;
}

export default function ChartDisplay({ chartData }: ChartDisplayProps) {
	if (!chartData) return null;

	const { chart_type, data, config } = chartData;

	if (!data || data.length === 0) {
		return (
			<div className="mt-5 p-5 bg-gray-50 rounded-lg shadow-md text-gray-400 text-sm text-center">
				No data available
			</div>
		);
	}

	// Pre-process date labels: detect ISO dates and format them cleanly
	const { processedData, isDateData } = useMemo(() => {
		if (!data || data.length === 0) return { processedData: data, isDateData: false };
		const labels = data.map((d) => String(d?.label ?? ""));
		const { isDate, granularity } = detectDateGranularity(labels);
		if (!isDate) return { processedData: data, isDateData: false };
		return {
			processedData: data.map((d) => ({
				...d,
				_rawLabel: d.label,
				label: formatDateLabel(String(d.label ?? ""), granularity),
			})),
			isDateData: true,
		};
	}, [data]);

	const xAxisStrategy = getXAxisStrategy(processedData.length, isDateData, processedData);
	const chartMargin = { left: 10, right: 10, top: 5, bottom: xAxisStrategy.bottomMargin };
	const showValueLabels = processedData.length <= 15;

	const renderChart = () => {
		switch (chart_type) {
			case "pie":
				return (
					<ResponsiveContainer width="100%" height={300}>
						<PieChart>
							<Pie
								data={processedData}
								dataKey="value"
								nameKey="label"
								cx="50%"
								cy="50%"
								outerRadius={100}
								label={({ label, percent }) =>
									`${truncateLabel(label, 18)} (${(percent * 100).toFixed(0)}%)`
								}
								labelLine={true}
							>
								{processedData.map((_entry, index) => (
									<Cell
										key={`cell-${index}`}
										fill={COLORS[index % COLORS.length]}
									/>
								))}
							</Pie>
							<Tooltip content={<PieTooltip />} />
						</PieChart>
					</ResponsiveContainer>
				);
			case "bar":
				return (
					<ResponsiveContainer width="100%" height={300}>
						<BarChart data={processedData} margin={chartMargin}>
							<CartesianGrid strokeDasharray="3 3" vertical={false} />
							<XAxis
								dataKey="label"
								tick={xAxisStrategy.tick}
								interval={xAxisStrategy.interval}
							/>
							<YAxis tickFormatter={(v) => formatCompactNumber(v)} />
							<Tooltip content={<FullLabelTooltip />} />
							<Bar dataKey="value" fill="#0088FE">
								{showValueLabels && (
									<LabelList
										dataKey="value"
										position="top"
										formatter={(v: number) => formatCompactNumber(v)}
										fontSize={10}
										fill="#555"
									/>
								)}
							</Bar>
						</BarChart>
					</ResponsiveContainer>
				);
			case "line":
				return (
					<ResponsiveContainer width="100%" height={300}>
						<LineChart data={processedData} margin={chartMargin}>
							<CartesianGrid strokeDasharray="3 3" vertical={false} />
							<XAxis
								dataKey="label"
								tick={xAxisStrategy.tick}
								interval={xAxisStrategy.interval}
							/>
							<YAxis tickFormatter={(v) => formatCompactNumber(v)} />
							<Tooltip content={<FullLabelTooltip />} />
							<Line
								type="monotone"
								dataKey="value"
								stroke="#8884D8"
								strokeWidth={2}
								dot={{ r: 4 }}
							/>
						</LineChart>
					</ResponsiveContainer>
				);
			case "area":
				return (
					<ResponsiveContainer width="100%" height={300}>
						<AreaChart data={processedData} margin={chartMargin}>
							<CartesianGrid strokeDasharray="3 3" vertical={false} />
							<XAxis
								dataKey="label"
								tick={xAxisStrategy.tick}
								interval={xAxisStrategy.interval}
							/>
							<YAxis tickFormatter={(v) => formatCompactNumber(v)} />
							<Tooltip content={<FullLabelTooltip />} />
							<Area
								type="monotone"
								dataKey="value"
								stroke="#82CA9D"
								fill="#82CA9D"
								fillOpacity={0.6}
							/>
						</AreaChart>
					</ResponsiveContainer>
				);

			default:
				return <p>Unsupported chart type: {chart_type}</p>;
		}
	};

	return (
		<div className="mt-5 p-5 bg-gray-50 rounded-lg shadow-md">
			{config?.title && (
				<h3 className="text-base font-semibold text-gray-800 mb-4">
					{config.title}
				</h3>
			)}
			{renderChart()}
		</div>
	)
}
