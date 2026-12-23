import re
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any, Optional
import json

from utils.json_utils import json_extractor
from utils.logger import logger

# Column-name patterns for auto-detecting value semantics
_CURRENCY_PATTERNS = re.compile(
    r'(revenue|sales|cost|price|amount|total|balance|payment|invoice|profit|margin|budget|spend|fee|charge|income|expense|salary|wage|aed|usd|eur)',
    re.IGNORECASE
)
_PERCENT_PATTERNS = re.compile(
    r'(percent|pct|ratio|rate|share|proportion|margin_pct|growth_rate|churn|conversion)',
    re.IGNORECASE
)


class CreateVisualizationService:
    """Service for creating specific chart types"""

    def __init__(self):
        pass

    # Default currency for all monetary formatting
    DEFAULT_CURRENCY = "AED"

    @staticmethod
    def _sanitize_plotly_values(obj):
        """Recursively sanitize AI-generated Plotly config:
        - Convert string booleans/numbers to native types
        - Normalize currency symbols to DEFAULT_CURRENCY (AED)
        """
        currency = CreateVisualizationService.DEFAULT_CURRENCY
        if isinstance(obj, dict):
            sanitized = {}
            for k, v in obj.items():
                v = CreateVisualizationService._sanitize_plotly_values(v)
                # Normalize tickprefix: "$" -> "AED "
                if k == "tickprefix" and isinstance(v, str) and v.strip() in ("$", "USD", "US$"):
                    v = f"{currency} "
                sanitized[k] = v
            return sanitized
        if isinstance(obj, list):
            return [CreateVisualizationService._sanitize_plotly_values(v) for v in obj]
        if isinstance(obj, str):
            if obj == "True":
                return True
            if obj == "False":
                return False
            # Normalize currency in axis titles and hovertemplates
            # "Outstanding Amount ($)" -> "Outstanding Amount (AED)"
            if "($)" in obj:
                obj = obj.replace("($)", f"({currency})")
            if "(USD)" in obj:
                obj = obj.replace("(USD)", f"({currency})")
            # Hovertemplates: "%{y:$,.2f}" -> "AED %{y:,.2f}"
            # The "$" in D3 format specs is a currency prefix — replace with text prefix
            import re as _re
            obj = _re.sub(
                r'%\{([xy]):\$',
                lambda m: f'{currency} %{{{m.group(1)}:',
                obj
            )
            # Try numeric conversion for pure number strings
            try:
                if "." in obj:
                    return float(obj)
                return int(obj)
            except ValueError:
                pass
        return obj

    @staticmethod
    def _detect_axis_format(col_name: str, df: pd.DataFrame = None) -> dict:
        """Detect tick/hover format based on column name and data magnitude.

        Returns dict with tickformat + hoverformat for Plotly axis config.
        Rules:
        - Currency columns: comma-separated, no decimals if values >= 100
        - Percent columns: show as "15%"
        - Plain numeric: comma-separated, no decimals if values >= 100
        """
        if not col_name:
            return {}

        # Check data magnitude to decide decimal places
        large_values = True
        if df is not None and col_name in df.columns:
            try:
                abs_mean = df[col_name].dropna().abs().mean()
                large_values = abs_mean >= 100
            except Exception:
                pass

        if _PERCENT_PATTERNS.search(col_name):
            fmt = ",.0f" if large_values else ",.1f"
            return {"tickformat": fmt, "ticksuffix": "%", "hoverformat": fmt}

        if _CURRENCY_PATTERNS.search(col_name):
            fmt = ",.0f" if large_values else ",.2f"
            return {"tickformat": fmt, "ticksuffix": " AED", "hoverformat": fmt}

        # Default numeric
        fmt = ",.0f" if large_values else ",.2f"
        return {"tickformat": fmt, "hoverformat": fmt}
    
    @staticmethod
    def _apply_standard_layout(fig, df: pd.DataFrame = None, x_col: str = None, chart_type: str = "bar"):
        """Apply standard layout to prevent label/legend overlap across all chart types.

        - Positions legend horizontally at the top, just below chart title
        - Auto-rotates and truncates long x-axis tick labels
        - Adjusts margins to accommodate legend at top and rotated labels at bottom
        """
        # Legend: horizontal, centered at top just below title
        legend_cfg = dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=11),
        )

        # Determine if x-axis labels need rotation/truncation
        xaxis_cfg = {}
        if x_col and df is not None and x_col in df.columns:
            unique_vals = df[x_col].nunique()
            max_label_len = df[x_col].astype(str).str.len().max() if len(df) > 0 else 0

            if unique_vals > 6 or max_label_len > 15:
                xaxis_cfg["tickangle"] = -45

            # Truncate very long tick labels directly on trace data
            if max_label_len > 30 and fig.data:
                fig.update_traces(
                    x=[str(t)[:27] + "..." if len(str(t)) > 30 else t for t in (fig.data[0].x or [])]
                )
                xaxis_cfg["tickangle"] = -45

        # Bottom margin for rotated labels only (legend is now at top)
        bottom_margin = 60
        if xaxis_cfg.get("tickangle"):
            bottom_margin = 100

        fig.update_layout(
            legend=legend_cfg,
            margin=dict(b=bottom_margin, t=80),
            **{f"xaxis_{k}": v for k, v in xaxis_cfg.items()},
        )

    def create_visualization(self, df: pd.DataFrame, chart_type: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create enhanced visualization and return Plotly JSON data"""
        try:
            # Sanitize AI-generated plotly_config values (string bools/numbers -> native types)
            if "plotly_config" in config:
                config["plotly_config"] = self._sanitize_plotly_values(config["plotly_config"])

            chart_methods = {
                'bar': self._create_bar_chart,
                'horizontal_bar': self._create_bar_chart,  # Maps to bar but uses config to flip
                'line': self._create_line_chart,
                'scatter': self._create_scatter_chart,
                'pie': self._create_pie_chart,
                'histogram': self._create_histogram,
                'box': self._create_box_plot,
                'heatmap': self._create_heatmap,
                'table': self._create_table,
                'treemap': self._create_treemap,
                'big_number': self._create_big_number,
                'advanced_kpi': self._create_big_number,
            }
            
            if chart_type in chart_methods:
                return chart_methods[chart_type](df, config)
            else:
                return self._create_fallback_chart(df, config)
                
        except Exception as e:
            logger.error(f"Visualization creation failed for {chart_type}: {e}")
            return {
                "chart_type": "error",
                "chart_data": {"error": f"Visualization failed: {str(e)}"},
                "title": config.get('title', 'Chart'),
                "config": config
            }
    
    def _create_big_number(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Big Number / Indicator chart"""
        y_col = config.get('y')
        title = config.get('title', 'Metric')
        agg = config.get('aggregation', 'sum')

        val = 0
        if y_col and y_col in df.columns:
            if agg == 'sum':
                val = df[y_col].sum()
            elif agg == 'mean':
                val = df[y_col].mean()
            elif agg == 'count':
                val = df[y_col].count()
            else:
                val = df[y_col].sum()
        elif len(df) == 1:
            # Scalar SQL result (e.g. SELECT SUM(x) FROM table): extract the value
            # from the last column of the single row (aggregated value)
            try:
                raw = df.iloc[0, -1]
                val = float(raw) if raw is not None else 0
            except (ValueError, TypeError, IndexError):
                val = 0
        else:
            # Multi-row fallback: try first numeric column sum
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                val = df[numeric_cols[0]].sum()
            else:
                val = len(df)

        fig = go.Figure(go.Indicator(
            mode="number",
            value=val,
            title={"text": title}
        ))
        
        fig.update_layout(paper_bgcolor="white")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "big_number",
                "y": y_col
            }
        }
    
    def _create_bar_chart(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create bar chart with Plotly JSON (Supports Horizontal)"""
        x_col = config.get('x')
        y_col = config.get('y')
        title = config.get('title', 'Bar Chart')
        
        # Check if we need horizontal orientation
        is_horizontal = config.get('orientation') == 'h' or 'horizontal' in title.lower()
        
        if not x_col:
            return self._create_fallback_chart(df, config)
        
        if y_col:
            if df[x_col].dtype == 'object' and df[y_col].dtype in [np.number, 'float64', 'int64']:
                chart_df = df.groupby(x_col)[y_col].mean().reset_index()
                
                if is_horizontal:
                     # For horizontal, swap x and y in args, and set orientation
                     fig = px.bar(chart_df, x=y_col, y=x_col, title=title, orientation='h')
                else:
                     fig = px.bar(chart_df, x=x_col, y=y_col, title=title)
            else:
                 if is_horizontal:
                     fig = px.bar(df, x=y_col, y=x_col, title=title, orientation='h')
                 else:
                     fig = px.bar(df, x=x_col, y=y_col, title=title)
        else:
            value_counts = df[x_col].value_counts().reset_index()
            value_counts.columns = [x_col, 'count']
            if is_horizontal:
                fig = px.bar(value_counts, x='count', y=x_col, title=title, orientation='h')
            else:
                fig = px.bar(value_counts, x=x_col, y='count', title=title)
        
        layout_update = {
            "xaxis_title": y_col if is_horizontal else x_col,
            "yaxis_title": x_col if is_horizontal else (y_col if y_col else 'Count'),
            "showlegend": False
        }
        # Apply smart tick formatting to the value axis
        value_col = x_col if is_horizontal else (y_col or 'count')
        axis_fmt = self._detect_axis_format(value_col, df)
        value_axis = "xaxis" if is_horizontal else "yaxis"
        for key, val in axis_fmt.items():
            layout_update[f"{value_axis}_{key}"] = val
        fig.update_layout(**layout_update)
        self._apply_standard_layout(fig, df, x_col if not is_horizontal else y_col, "bar")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "bar",
                "x": x_col,
                "y": y_col,
                "orientation": 'h' if is_horizontal else 'v'
            }
        }
    
    def _create_line_chart(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create line chart with Plotly JSON.
        UPDATED: Supports existing Layout config to preserve Dual Axis settings if passed.
        """
        x_col = config.get('x')
        y_col = config.get('y')
        title = config.get('title', 'Line Chart')
        
        if not x_col or not y_col:
            return self._create_fallback_chart(df, config)
        
        # Sort for line continuity
        if df[x_col].dtype in [np.number, 'float64', 'int64']:
            chart_df = df.sort_values(x_col)
        else:
            chart_df = df
        
        # Use PX for basic, but GO for advanced/dual
        fig = px.line(chart_df, x=x_col, y=y_col, title=title)
        
        # Preserve any custom layout passed via config (e.g. from AI)
        if config.get("plotly_config", {}).get("layout"):
            sanitized_layout = self._sanitize_plotly_values(config["plotly_config"]["layout"])
            fig.update_layout(sanitized_layout)
        else:
            y_fmt = self._detect_axis_format(y_col, df)
            layout_update = {"xaxis_title": x_col, "yaxis_title": y_col}
            for key, val in y_fmt.items():
                layout_update[f"yaxis_{key}"] = val
            fig.update_layout(**layout_update)
        self._apply_standard_layout(fig, chart_df, x_col, "line")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "line",
                "x": x_col,
                "y": y_col
            }
        }

    def _create_scatter_chart(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create scatter plot with Plotly JSON"""
        x_col = config.get('x')
        y_col = config.get('y')
        title = config.get('title', 'Scatter Plot')
        
        if not x_col or not y_col:
            return self._create_fallback_chart(df, config)
        
        fig = px.scatter(df, x=x_col, y=y_col, title=title)
        
        if len(df) > 2:
            fig.update_traces(mode='markers')
        
        x_fmt = self._detect_axis_format(x_col, df)
        y_fmt = self._detect_axis_format(y_col, df)
        layout_update = {"xaxis_title": x_col, "yaxis_title": y_col}
        for key, val in x_fmt.items():
            layout_update[f"xaxis_{key}"] = val
        for key, val in y_fmt.items():
            layout_update[f"yaxis_{key}"] = val
        fig.update_layout(**layout_update)
        self._apply_standard_layout(fig, df, x_col, "scatter")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "scatter",
                "x": x_col,
                "y": y_col
            }
        }
    
    def _create_pie_chart(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create pie chart with Plotly JSON"""
        x_col = config.get('x')
        y_col = config.get('y')
        title = config.get('title', 'Pie Chart')
        
        if not x_col:
            return self._create_fallback_chart(df, config)
        
        if y_col and df[y_col].dtype in [np.number, 'float64', 'int64']:
            chart_df = df.groupby(x_col)[y_col].sum().reset_index()
            fig = px.pie(chart_df, names=x_col, values=y_col, title=title)
        else:
            value_counts = df[x_col].value_counts().reset_index()
            value_counts.columns = [x_col, 'count']
            fig = px.pie(value_counts, names=x_col, values='count', title=title)
        self._apply_standard_layout(fig, df, x_col, "pie")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "pie",
                "x": x_col,
                "y": y_col
            }
        }

    def _create_histogram(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create histogram with Plotly JSON"""
        x_col = config.get('x')
        title = config.get('title', 'Histogram')
        
        if not x_col or df[x_col].dtype not in [np.number, 'float64', 'int64']:
            return self._create_fallback_chart(df, config)
        
        fig = px.histogram(df, x=x_col, title=title)
        
        x_fmt = self._detect_axis_format(x_col, df)
        layout_update = {"xaxis_title": x_col, "yaxis_title": "Frequency", "bargap": 0.1}
        for key, val in x_fmt.items():
            layout_update[f"xaxis_{key}"] = val
        fig.update_layout(**layout_update)
        self._apply_standard_layout(fig, df, x_col, "histogram")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "histogram",
                "x": x_col
            }
        }
    
    def _create_box_plot(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create box plot with Plotly JSON"""
        x_col = config.get('x')
        y_col = config.get('y')
        title = config.get('title', 'Box Plot')
        
        if not y_col or df[y_col].dtype not in [np.number, 'float64', 'int64']:
            return self._create_fallback_chart(df, config)
        
        if x_col:
            fig = px.box(df, x=x_col, y=y_col, title=title)
        else:
            fig = px.box(df, y=y_col, title=title)

        y_fmt = self._detect_axis_format(y_col, df)
        layout_update = {}
        for key, val in y_fmt.items():
            layout_update[f"yaxis_{key}"] = val
        if layout_update:
            fig.update_layout(**layout_update)
        self._apply_standard_layout(fig, df, x_col, "box")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "box",
                "x": x_col,
                "y": y_col
            }
        }
    
    def _create_heatmap(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create heatmap with Plotly JSON"""
        title = config.get('title', 'Correlation Heatmap')
        
        numeric_df = df.select_dtypes(include=[np.number])
        
        if numeric_df.empty or len(numeric_df.columns) < 2:
            return self._create_fallback_chart(df, config)
        
        corr_matrix = numeric_df.corr()
        
        fig = px.imshow(
            corr_matrix,
            title=title,
            aspect="auto",
            color_continuous_scale='RdBu_r',
            zmin=-1,
            zmax=1
        )
        
        fig.update_layout(
            xaxis_title="Variables",
            yaxis_title="Variables"
        )
        self._apply_standard_layout(fig, chart_type="heatmap")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "heatmap"
            }
        }
    
    def _create_treemap(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create treemap with Plotly JSON"""
        x_col = config.get('x')  # Used as category/names
        y_col = config.get('y')  # Used as value/size
        title = config.get('title', 'Treemap')

        if not x_col or not y_col:
             return self._create_fallback_chart(df, config)

        # Aggregate data
        if df[y_col].dtype in [np.number, 'float64', 'int64']:
            chart_df = df.groupby(x_col)[y_col].sum().reset_index()
            fig = px.treemap(chart_df, path=[x_col], values=y_col, title=title)
        else:
            return self._create_fallback_chart(df, config)
        self._apply_standard_layout(fig, chart_type="treemap")

        return {
            "chart_type": "plotly",
            "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
            "title": title,
            "config": {
                "type": "treemap",
                "x": x_col,
                "y": y_col
            }
        }
    
    def _create_table(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create table data as JSON"""
        title = config.get('title', 'Data Table')
        limit = config.get('limit', 10)
        
        table_data = df.head(limit).to_dict('records')
        
        return {
            "chart_type": "table",
            "chart_data": {
                "data": json_extractor.make_data_serializable(table_data),
                "columns": df.columns.tolist(),
                "title": title
            },
            "title": title,
            "config": {
                "type": "table",
                "limit": limit
            }
        }
    
    def _create_fallback_chart(self, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create fallback chart when primary chart fails"""
        title = config.get('title', 'Data Overview')
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            col = numeric_cols[0]
            value_counts = df[col].value_counts().head(10).reset_index()
            value_counts.columns = [col, 'count']
            fig = px.bar(value_counts, x=col, y='count', title=title)
            
            return {
                "chart_type": "plotly",
                "chart_data": json_extractor.make_data_serializable(fig.to_dict()),
                "title": title,
                "config": {
                    "type": "bar",
                    "fallback": True
                }
            }
        else:
            return self._create_table(df, {"title": title, "limit": 5})