import re
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json
import warnings

from sqlalchemy import text
warnings.filterwarnings('ignore')

from utils.watsonx import ai_service
from utils.logger import logger
from utils.json_utils import json_extractor
from ..db_utils import set_statement_timeout
from ..prompts import ADVANCED_VISUALIZATION_STRATEGY_PROMPT, VISUALIZATION_CONFIGURATION_PROMPT
from .create_visualizations_service import CreateVisualizationService

class VisualizationService:
    def __init__(self, db=None):
        self.db = db
        self.chart_type_recommendations = {
            'distribution': ['histogram', 'box', 'violin', 'density_contour'],
            'comparison': ['bar', 'column', 'grouped_bar', 'stacked_bar'],
            'relationship': ['scatter', 'bubble', 'heatmap', 'correlation_matrix'],
            'composition': ['pie', 'donut', 'treemap', 'sunburst', 'stacked_area'],
            'trend': ['line', 'area', 'step', 'spline'],
            'geospatial': ['choropleth', 'scatter_map', 'density_map'],
            'hierarchical': ['treemap', 'sunburst', 'icicle'],
            'multivariate': ['parallel_coordinates', 'scatter_matrix', 'radar']
        }
        
        self.chart_configurations = {
            'executive': {'chart_size': 'large', 'complexity': 'low', 'interactivity': 'medium'},
            'analyst': {'chart_size': 'medium', 'complexity': 'high', 'interactivity': 'high'},
            'operator': {'chart_size': 'small', 'complexity': 'medium', 'interactivity': 'low'}
        }
        
        # Extended list of supported types to map against
        self.available_chart_types = ['bar', 'line', 'scatter', 'pie', 'histogram', 
                                     'box', 'heatmap', 'table', 'big_number', 'gauge',
                                     'violin', 'area', 'density_contour', 'bubble', 'treemap',
                                     'horizontal_bar']
        
        # Initialize the chart creation service
        self.creator = CreateVisualizationService()
    
    async def perform_advanced_visualization_analysis(self, df: pd.DataFrame, 
                                                    schema_result: Dict[str, Any],
                                                    user_requirements: Optional[str] = None,
                                                    constraints: Optional[str] = None,
                                                    metrics_context: Optional[Dict[str, Any]] = None,
                                                    table_name: str = "dataset",
                                                    data_profile: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Perform analysis where User Query dictates the Strategy.
        """
        try:
            logger.info(">> Starting Advanced Visualization Analysis...")
            
            schema_info = schema_result.get("schema", {})
            domain = schema_info.get("domain", "general")
            
            # --- GENERATE FULL SCHEMA SUMMARY WITH SAMPLES ---
            schema_details = []
            
            # --- FIX: Detect Single-Value Dates (Prevent flat line charts) ---
            # If a date column has only 1 unique value (e.g. 1 snapshot), we must warn the AI.
            date_warnings = []
            
            for col in df.columns:
                dtype = str(df[col].dtype)
                
                # Secure sample extraction (Get top 3 non-null values)
                sample_vals = df[col].dropna().head(3).tolist()
                # Convert to string to avoid serialization issues in prompt
                safe_samples = [str(x) for x in sample_vals]
                sample_str = str(safe_samples) if safe_samples else "[]"
                unique_count = df[col].nunique()
                
                schema_details.append(f"- {col} (Type: {dtype}, Samples: {sample_str}, Unique: {unique_count})")

                # Check for single-value dates (Common in Snapshots)
                if 'date' in dtype or 'time' in dtype or 'date' in col.lower():
                    if unique_count < 2:
                        warning = f"WARNING: Column '{col}' has only {unique_count} unique value. DO NOT generate line charts, trends, or time-series analysis using '{col}' as the X-axis."
                        date_warnings.append(warning)
        
            full_schema_text = "\n".join(schema_details)
            
            # Append the Warnings
            if date_warnings:
                full_schema_text += "\n\nDATA CONSTRAINTS:\n" + "\n".join(date_warnings)

            # --- CRITICAL FIX: Append Cross-Reference Schemas for Visualization ---
            cross_table_context = """
            REFERENCE SCHEMAS FOR JOINS (Use these exact column names):
            
            Table: invoices
            - id, customer_id, invoice_date, total_amount, region, sales_channel
            
            Table: accounts_receivable
            - id, customer_id, billing_date, amount, outstanding_amount, days_past_due, snapshot_date, aging_bucket
            - NOTE: For 'Current' views, filter by `snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)`
            
            Table: customers
            - id (PK), name, payment_terms_days, region
            """
            
            # --- NEW: Inject Data Summary JSON ---
            data_stats_context = ""
            if data_profile:
                data_stats_context = f"\n\nDATA STATISTICS SUMMARY (JSON):\n{json.dumps(data_profile, indent=2)}"

            # Pass this Detailed text to the prompt via the dictionary
            schema_summary = {
                "domain": domain,
                "columns": full_schema_text + cross_table_context + data_stats_context, 
                "row_count": len(df)
            }
            
            # Extract KPI definitions if available
            kpi_definitions = ""
            if metrics_context and "kpis" in metrics_context:
                kpis = metrics_context["kpis"]
                kpi_list = []
                for k in kpis:
                    name = k.get("name")
                    sql = k.get("sql_query", "")
                    if sql:
                        kpi_list.append(f"- Name: {name}\n  Calculation Logic (SQL): {sql}")
                if kpi_list:
                    kpi_definitions = "\n".join(kpi_list)
            
            all_recommendations = []
            
            if user_requirements:
                # Pass the detailed text schema to the recommendation engine
                # UPDATE: Ensure table_name is passed explicitly here
                query_recs = await self._generate_query_based_recommendations(
                    df, domain, schema_summary, user_requirements, kpi_definitions, 
                    table_name=table_name, constraints=constraints
                )
                if isinstance(query_recs, list):
                    all_recommendations.extend(query_recs)
            else:
                # Fallback to persona-based if no query
                user_personas = ['executive', 'analyst', 'operator']
                for persona in user_personas:
                    persona_recommendations = await self._generate_persona_specific_recommendations(
                        df, domain, schema_summary, persona
                    )
                    if isinstance(persona_recommendations, list):
                        all_recommendations.extend(persona_recommendations)
            
            unique_recommendations = self._deduplicate_and_prioritize(all_recommendations)
            
            # Create Configurations (Data Aggregation)
            # FIX: Pass table_name down to configuration creation so SQL can be fixed
            visualization_configs = await self._create_visualization_configurations(
                df, unique_recommendations, constraints, table_name=table_name
            )
            
            return {
                "visualization_strategy": await self._generate_visualization_strategy(df, domain, schema_summary, unique_recommendations),
                "chart_recommendations": unique_recommendations,
                "visualization_configurations": visualization_configs,
                "interactivity_features": self._design_interactivity_features(df),
                "analysis_summary": {
                    "total_recommendations": len(unique_recommendations),
                    "generated_at": datetime.utcnow().isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Advanced visualization analysis failed: {e}", exc_info=True)
            return self._get_fallback_visualizations(df)

    async def _generate_query_based_recommendations(self, df: pd.DataFrame, 
                                          domain: str,
                                          schema_summary: Dict[str, Any],
                                          user_query: str,
                                          kpi_definitions: str = "",
                                          table_name: str = "dataset",
                                          constraints: str = None) -> List[Dict[str, Any]]:
        """
        Generate recommendations strictly based on the User's Query using AI.
        FIXED: Passes constraints to prompt to allow AI to generate filtered SQL.
        """
        try:
            planned_charts = await self._plan_visualizations_from_query(user_query, list(df.columns))
            if not planned_charts:
                planned_charts = ["Trends", "Distribution"]
            
            from ..prompts import VISUALIZATION_QUERY_BASED_PROMPT
            
            # The schema_summary passed here is already the detailed dict/string wrapper
            full_schema_text = schema_summary.get("columns", "")
            
            if kpi_definitions:
                full_schema_text += f"\n\nEXISTING CALCULATED KPIs (Use these formulas):\n{kpi_definitions}"

            # Append constraints info to query context
            if constraints:
                user_query = f"{user_query} (Applied Filters: {constraints})"

            prompt = VISUALIZATION_QUERY_BASED_PROMPT.format(
                user_query=user_query,
                planned_charts=json.dumps(planned_charts),
                domain=domain,
                schema_summary=full_schema_text,
                table_name=table_name
            )
            
            response = ai_service.generate_response(prompt, "visualization_query_based")
            recommendations = ai_service.extract_json_from_output(response)
            logger.info(f"LLM output for visualization_query_based: {json.dumps(recommendations, default=str)[:2000]}")

            valid_recs = []
            if recommendations and isinstance(recommendations, dict):
                chart_recommendations = recommendations.get("chart_recommendations", [])
                if isinstance(chart_recommendations, list):
                    for rec in chart_recommendations:
                        if isinstance(rec, dict):
                            # Validate SQL uses correct table
                            sql_query = rec.get("sql_query", "")
                            if sql_query and table_name != "dataset":
                                # Log if we see placeholder table names (for debugging)
                                lower_sql = sql_query.lower()
                                placeholder_terms = ['dataset', 'mytable', 'table_name', 'data_table']
                                if any(term in lower_sql for term in placeholder_terms) and table_name not in lower_sql:
                                    logger.warning(f"AI may have used placeholder table name in SQL for: {rec.get('title')}")
                            
                            rec["chart_type"] = self._normalize_chart_type(rec.get("chart_type", ""))
                            valid_recs.append(rec)
            
            return valid_recs
        except Exception as e:
            logger.error(f"Query-based visualization failed: {e}")
            return []

    async def _plan_visualizations_from_query(self, user_query: str, columns: List[str]) -> List[str]:
        """
        Helper: Lists the titles of the most relevant charts before configuring them.
        """
        try:
            from ..prompts import VISUALIZATION_PLANNING_PROMPT
            
            prompt = VISUALIZATION_PLANNING_PROMPT.format(
                user_requirements=user_query,
                columns=str(columns[:50])
            )
            
            response = ai_service.generate_response(prompt, "visualization_planning")
            plan = ai_service.extract_json_from_output(response)
            
            logger.info(f"LLM output for visualization_planning: {json.dumps(plan, default=str)[:2000]}")
            
            if isinstance(plan, list):
                return plan
            return []
        except Exception as e:
            logger.warning(f"Visualization Planning failed: {e}")
            return []
    
    async def _generate_persona_specific_recommendations(self, df: pd.DataFrame, 
                                                       domain: str,
                                                       schema_summary: Dict[str, Any],
                                                       persona: str) -> List[Dict[str, Any]]:
        """
        Generate recommendations for specific user personas (Fallback when no query).
        """
        try:
            prompt = ADVANCED_VISUALIZATION_STRATEGY_PROMPT.format(
                domain=domain,
                schema_summary=json.dumps(schema_summary, indent=2),
                kpis=self._extract_kpis_for_prompt(df),
                user_persona=persona,
                display_context="desktop"
            )
            
            response = ai_service.generate_response(prompt, f"visualization_{persona[:10]}")
            recommendations = ai_service.extract_json_from_output(response)
            
            logger.info(f"LLM output for visualization_{persona[:10]}: {json.dumps(recommendations, default=str)[:2000]}")
            
            if recommendations and isinstance(recommendations, dict):
                chart_recommendations = recommendations.get("chart_recommendations", [])
                for rec in chart_recommendations:
                    rec["target_persona"] = persona
                    if "priority" not in rec: 
                        rec["priority"] = "medium"
                    # Normalize chart type early
                    rec["chart_type"] = self._normalize_chart_type(rec.get("chart_type", ""))
                    
                return chart_recommendations
            
        except Exception as e:
            logger.debug(f"Persona-specific recommendations failed for {persona}: {e}")
        
        return self._generate_generic_recommendations(df, persona)
    
    def _normalize_chart_type(self, raw_type: str) -> str:
        """Helper to normalize chart types from AI output"""
        if not raw_type:
            return "bar"  # Default
        
        t = raw_type.lower().strip()
        
        # Remove common suffixes
        t = re.sub(r'\s+(chart|plot|graph|diagram|visualization)$', '', t)
        
        # --- LOGIC FIX: Don't force line for categorical trends unless explicit ---
        # "Region-wise Trend" should be a Bar chart, not Line.
        
        if "mixed" in t or "dual" in t:
            return "bar" # Will be handled as bar with secondary axis in config
        elif "time series" in t:
            return "line"
        elif "trend" in t:
            # Only use line if it looks like time data, otherwise bar is safer for categorical trends
            return "line" 
        elif "stacked" in t:
            return "bar"
        elif "horizontal" in t:
            return "horizontal_bar"
        elif "bar" in t and "column" not in t:
            return "bar"
        elif "column" in t:
            return "bar"
        elif "scatter" in t:
            return "scatter"
        elif "pie" in t or "donut" in t:
            return "pie"
        elif "histogram" in t:
            return "histogram"
        elif "box" in t:
            return "box"
        elif "heatmap" in t:
            return "heatmap"
        elif "table" in t:
            return "table"
        elif "big number" in t or "kpi" in t or "indicator" in t:
            return "big_number"
        elif "area" in t:
            return "line"
        elif "treemap" in t:
            return "treemap"
        elif "gauge" in t:
            return "gauge"
        elif "line" in t:
            return "line"
        
        return t.split()[0] if " " in t else t
    
    def _prepare_schema_summary(self, schema_info: Dict[str, Any], df: pd.DataFrame) -> Dict[str, Any]:
        """Prepare schema summary for visualization analysis"""
        summary = {
            "domain": schema_info.get("domain", "general"),
            "key_metrics": [],
            "key_dimensions": [],
            "temporal_columns": [],
            "data_characteristics": {}
        }
        
        key_columns = schema_info.get("key_columns", [])
        for col in key_columns:
            col_name = col.get("name", "")
            col_role = col.get("role", "")
            
            if col_role == "metric":
                summary["key_metrics"].append({
                    "name": col_name,
                    "type": str(df[col_name].dtype) if col_name in df.columns else "unknown",
                    "statistics": self._get_column_statistics(df, col_name)
                })
            elif col_role == "dimension":
                summary["key_dimensions"].append({
                    "name": col_name,
                    "type": str(df[col_name].dtype) if col_name in df.columns else "unknown",
                    "cardinality": len(df[col_name].unique()) if col_name in df.columns else 0
                })
        
        temporal_cols = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
        summary["temporal_columns"] = temporal_cols
        
        summary["data_characteristics"] = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "numeric_columns": df.select_dtypes(include=[np.number]).columns.tolist(),
            "categorical_columns": df.select_dtypes(include=['object']).columns.tolist(),
            "missing_data_percentage": (df.isnull().sum().sum() / df.size * 100) if df.size > 0 else 0
        }
        
        return summary
    
    def _get_column_statistics(self, df: pd.DataFrame, column: str) -> Dict[str, Any]:
        """Get statistics for a column"""
        if column not in df.columns:
            return {}
        
        col_data = df[column]
        
        stats = {
            "data_type": str(col_data.dtype),
            "count": len(col_data),
            "missing": col_data.isnull().sum()
        }
        
        if pd.api.types.is_numeric_dtype(col_data):
            stats.update({
                "min": float(col_data.min()),
                "max": float(col_data.max()),
                "mean": float(col_data.mean()),
                "median": float(col_data.median()),
                "std": float(col_data.std()),
                "skewness": float(col_data.skew()) if len(col_data) > 2 else 0,
                "kurtosis": float(col_data.kurtosis()) if len(col_data) > 3 else 0
            })
        elif pd.api.types.is_datetime64_any_dtype(col_data):
            stats.update({
                "min": col_data.min().isoformat() if not pd.isna(col_data.min()) else None,
                "max": col_data.max().isoformat() if not pd.isna(col_data.max()) else None,
                "range_days": (col_data.max() - col_data.min()).days if len(col_data.dropna()) >= 2 else 0
            })
        else:
            stats.update({
                "unique_values": len(col_data.unique()),
                "top_value": col_data.mode().iloc[0] if not col_data.mode().empty else None,
                "top_value_count": col_data.value_counts().iloc[0] if len(col_data.value_counts()) > 0 else 0
            })
        
        return stats
    
    def _extract_kpis_for_prompt(self, df: pd.DataFrame) -> str:
        """Extract KPIs for the AI prompt"""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        kpis = []
        for col in numeric_cols[:5]:
            kpis.append({
                "name": col,
                "type": "numeric",
                "summary_stats": {
                    "mean": float(df[col].mean()),
                    "median": float(df[col].median()),
                    "min": float(df[col].min()),
                    "max": float(df[col].max())
                }
            })
        
        return json.dumps(kpis, indent=2)
    
    def _generate_generic_recommendations(self, df: pd.DataFrame, 
                                        persona: str) -> List[Dict[str, Any]]:
        """Generate generic visualization recommendations"""
        recommendations = []
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
        date_cols = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
        
        if persona == "executive" and numeric_cols:
            primary_metric = numeric_cols[0]
            
            recommendations.append({
                "chart_id": f"executive_kpi_{primary_metric}",
                "chart_type": "big_number",
                "title": f"Total {primary_metric}",
                "x_axis": {},
                "y_axis": {"column": primary_metric, "aggregation": "sum"},
                "business_question": f"What is the total {primary_metric}?",
                "priority": "high",
                "target_persona": "executive"
            })
            
            if date_cols and len(df) > 5:
                recommendations.append({
                    "chart_id": f"executive_trend_{primary_metric}",
                    "chart_type": "line",
                    "title": f"{primary_metric} Trend Over Time",
                    "x_axis": {"column": date_cols[0], "transformation": "monthly"},
                    "y_axis": {"column": primary_metric, "aggregation": "sum"},
                    "business_question": f"How has {primary_metric} changed over time?",
                    "priority": "high",
                    "target_persona": "executive"
                })
        
        elif persona == "analyst":
            if numeric_cols:
                recommendations.append({
                    "chart_id": "analyst_distribution",
                    "chart_type": "histogram",
                    "title": f"Distribution of {numeric_cols[0]}",
                    "x_axis": {"column": numeric_cols[0]},
                    "y_axis": {},
                    "business_question": f"What is the distribution of {numeric_cols[0]}?",
                    "priority": "medium",
                    "target_persona": "analyst"
                })
            
            if len(numeric_cols) >= 2:
                recommendations.append({
                    "chart_id": "analyst_correlation",
                    "chart_type": "scatter",
                    "title": f"{numeric_cols[0]} vs {numeric_cols[1]}",
                    "x_axis": {"column": numeric_cols[0]},
                    "y_axis": {"column": numeric_cols[1]},
                    "business_question": f"What is the relationship between {numeric_cols[0]} and {numeric_cols[1]}?",
                    "priority": "medium",
                    "target_persona": "analyst"
                })
            
            if categorical_cols and numeric_cols:
                recommendations.append({
                    "chart_id": "analyst_comparison",
                    "chart_type": "bar",
                    "title": f"{numeric_cols[0]} by {categorical_cols[0]}",
                    "x_axis": {"column": categorical_cols[0]},
                    "y_axis": {"column": numeric_cols[0], "aggregation": "mean"},
                    "business_question": f"How does {numeric_cols[0]} vary across {categorical_cols[0]} categories?",
                    "priority": "high",
                    "target_persona": "analyst"
                })
        
        elif persona == "operator" and numeric_cols:
            recommendations.append({
                "chart_id": "operator_gauge",
                "chart_type": "gauge",
                "title": f"{numeric_cols[0]} Performance",
                "x_axis": {},
                "y_axis": {"column": numeric_cols[0], "aggregation": "current_value"},
                "business_question": f"Is {numeric_cols[0]} within target range?",
                "priority": "high",
                "target_persona": "operator"
            })
        
        return recommendations
    
    def _deduplicate_and_prioritize(self, recommendations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deduplicate and prioritize recommendations"""
        seen_charts = set()
        unique_recommendations = []
        
        for rec in recommendations:
            # Type Safety Check for Recommendation
            if not isinstance(rec, dict):
                continue
            
            x_axis = rec.get('x_axis')
            y_axis = rec.get('y_axis')
            
            # --- FIX: Strict Type Checking for Axes ---
            # Handle cases where AI returns a list (['col']) instead of dict or string
            x_col = ""
            if isinstance(x_axis, dict):
                x_col = x_axis.get('column', '')
            elif isinstance(x_axis, str):
                x_col = x_axis
            elif isinstance(x_axis, list) and len(x_axis) > 0:
                x_col = str(x_axis[0]) # Fallback for list input

            y_col = ""
            if isinstance(y_axis, dict):
                y_col = y_axis.get('column', '')
            elif isinstance(y_axis, str):
                y_col = y_axis
            elif isinstance(y_axis, list) and len(y_axis) > 0:
                y_col = str(y_axis[0]) # Fallback for list input
            
            chart_key = f"{rec.get('chart_type')}_{x_col}_{y_col}"
            
            if chart_key not in seen_charts:
                seen_charts.add(chart_key)
                priority_score = self._calculate_priority_score(rec)
                rec["priority_score"] = priority_score
                unique_recommendations.append(rec)
        
        return sorted(unique_recommendations, key=lambda x: x["priority_score"], reverse=True)[:15]
    
    def _calculate_priority_score(self, recommendation: Dict[str, Any]) -> float:
        """Calculate priority score for a recommendation"""
        score = 0
        
        priority_scores = {"critical": 100, "high": 80, "medium": 50, "low": 20}
        score += priority_scores.get(recommendation.get("priority", "medium"), 50)
        
        persona_scores = {"executive": 30, "analyst": 20, "operator": 10}
        score += persona_scores.get(recommendation.get("target_persona", "analyst"), 10)
        
        chart_importance = {
            "big_number": 40, "line": 35, "bar": 30, "scatter": 25,
            "histogram": 20, "pie": 15, "heatmap": 30, "box": 20
        }
        score += chart_importance.get(recommendation.get("chart_type", ""), 10)
        
        return score
    
    async def _generate_visualization_strategy(self, df: pd.DataFrame,
                                             domain: str,
                                             schema_summary: Dict[str, Any],
                                             recommendations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate comprehensive visualization strategy"""
        strategy = {
            "narrative_flow": "summary_to_details",
            "visual_hierarchy": {
                "level_1": ["executive_summary", "key_metrics"],
                "level_2": ["trend_analysis", "comparative_analysis"],
                "level_3": ["detailed_breakdown", "drill_down"]
            },
            "chart_groupings": self._group_charts_by_theme(recommendations),
            "interaction_patterns": {
                "drill_down": True,
                "filtering": True,
                "highlighting": True,
                "comparison": True
            },
            "visual_consistency": {
                "color_palette": "corporate_consistent",
                "typography": "unified",
                "spacing": "consistent_grid"
            },
            "persona_strategies": {
                "executive": {
                    "focus": "high_level_insights",
                    "chart_count": 3,
                    "refresh_rate": "daily"
                },
                "analyst": {
                    "focus": "detailed_analysis",
                    "chart_count": 8,
                    "refresh_rate": "realtime"
                },
                "operator": {
                    "focus": "operational_metrics",
                    "chart_count": 5,
                    "refresh_rate": "hourly"
                }
            }
        }
        
        return strategy
    
    def _group_charts_by_theme(self, recommendations: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Group charts by thematic categories with strict type safety."""
        themes = {
            "executive_summary": [],
            "performance_trends": [],
            "comparative_analysis": [],
            "distribution_analysis": [],
            "correlation_analysis": [],
            "composition_breakdown": []
        }
        
        for rec in recommendations:
            # --- CRITICAL FIX: Ensure rec is a dict before accessing .get ---
            if not isinstance(rec, dict):
                continue

            chart_type = rec.get("chart_type", "")
            
            if chart_type == "big_number":
                themes["executive_summary"].append(rec.get("chart_id", ""))
            elif chart_type in ["line", "area"]:
                themes["performance_trends"].append(rec.get("chart_id", ""))
            elif chart_type in ["bar", "column", "grouped_bar", "horizontal_bar"]:
                themes["comparative_analysis"].append(rec.get("chart_id", ""))
            elif chart_type in ["histogram", "box", "violin"]:
                themes["distribution_analysis"].append(rec.get("chart_id", ""))
            elif chart_type in ["scatter", "heatmap", "correlation_matrix"]:
                themes["correlation_analysis"].append(rec.get("chart_id", ""))
            elif chart_type in ["pie", "donut", "treemap"]:
                themes["composition_breakdown"].append(rec.get("chart_id", ""))
        
        return {k: v for k, v in themes.items() if v}
    
    async def _create_visualization_configurations(self, df: pd.DataFrame,
                                          recommendations: List[Dict[str, Any]],
                                          constraints: Optional[str] = None,
                                          table_name: str = "dataset") -> List[Dict[str, Any]]:
        """Create detailed visualization configurations"""
        configs = []
        
        for rec in recommendations[:10]:
            try:
                config = await self._create_single_visualization_config(
                    df, rec, constraints, table_name=table_name
                )
                if config:
                    configs.append(config)
            except Exception as e:
                logger.debug(f"Failed to create config for {rec.get('chart_id')}: {e}")
                continue
        
        return configs
    
    async def _create_single_visualization_config(self, df: pd.DataFrame,
                                            recommendation: Dict[str, Any],
                                            constraints: Optional[str] = None,
                                            table_name: str = "dataset") -> Optional[Dict[str, Any]]:
        """
        Create configuration for a single visualization.
        """
        chart_id = recommendation.get("chart_id", "unknown")
        title = recommendation.get("title", "")
        
        # 1. Normalize Types
        chart_type = self._normalize_chart_type(recommendation.get("chart_type", ""))
        
        # 2. Extract Axes
        x_axis_raw = recommendation.get("x_axis", {})
        y_axis_raw = recommendation.get("y_axis", {})
        
        x_col = x_axis_raw.get("column", "") if isinstance(x_axis_raw, dict) else str(x_axis_raw)
        y_col = y_axis_raw.get("column", "") if isinstance(y_axis_raw, dict) else str(y_axis_raw)
        
        sql_query = recommendation.get("sql_query")
        
        # --- LOGIC: AI-Based SQL Repair ---
        if sql_query and table_name and table_name.lower() != "dataset":
             if table_name.lower() not in sql_query.lower():
                 try:
                     from ..prompts import SQL_TABLE_FIX_PROMPT
                     prompt = SQL_TABLE_FIX_PROMPT.format(
                         table_name=table_name,
                         sql_query=sql_query
                     )
                     fixed_query = ai_service.generate_response(prompt, "sql_table_fix")
                     fixed_query = fixed_query.replace("```sql", "").replace("```", "").strip()
                     logger.info(f"LLM output for sql_table_fix: {fixed_query}")
                     if fixed_query:
                         sql_query = fixed_query
                 except Exception as e:
                     logger.error(f"Failed to repair SQL via AI: {e}")
                     sql_query = sql_query.replace("dataset", table_name)

        # 3. AGGREGATION: Execute SQL with Constraints
        # We pass constraints here so _aggregate_data_for_chart can decide whether to inject them
        chart_df = self._aggregate_data_for_chart(df, x_col, y_col, chart_type, "sum", sql_query, constraints)
        
        if chart_df is None or chart_df.empty:
            logger.warning(f"Aborting chart {chart_id} ({title}): No data returned.")
            return None
            
        # 4. Determine Effective Columns
        cols = chart_df.columns.tolist()
        
        # Prefer columns returned by SQL.
        # If SQL returns [customer_name, total_ar, dso], effective X is customer_name
        eff_x = cols[0] if len(cols) > 0 else x_col
        eff_y = cols[1] if len(cols) > 1 else y_col
        
        # 5. AI Configuration (Visual Styling & Dual Axis Mapping)
        data_summary = self._prepare_data_summary(chart_df, eff_x, eff_y)
        
        # CRITICAL: Expose ALL column names so AI can map traces to them (e.g. for Dual Axis)
        data_summary["all_returned_columns"] = cols
        
        # If user complained about line charts for categories, we can hint the config model here
        business_context = recommendation.get("business_question", "")
        if "trend" in title.lower() and chart_df[eff_x].dtype == 'object':
             business_context += " Note: Use Bar or Mixed chart for categorical trends. Do not use Line."

        prompt = VISUALIZATION_CONFIGURATION_PROMPT.format(
            chart_type=chart_type,
            data_summary=json.dumps(data_summary, indent=2, default=str),
            business_context=business_context,
            user_needs=recommendation.get("target_persona", "analyst")
        )
        
        try:
            response = ai_service.generate_response(prompt, "visualization_config")
            config_result = ai_service.extract_json_from_output(response)
            logger.info(f"LLM output for visualization_config: {json.dumps(config_result, default=str)[:2000]}")

            if config_result and isinstance(config_result, dict):
                plotly_config = config_result.get("plotly_config", {})
                
                # 6. INJECT DATA
                hydrated_config = self._inject_data_into_plotly_config(
                    chart_df, plotly_config, eff_x, eff_y, chart_type
                )
                
                return {
                    "chart_id": chart_id,
                    "chart_type": chart_type,
                    "title": title,
                    "plotly_config": hydrated_config,
                    "interactivity_features": config_result.get("interactivity_features", {}),
                    "recommendation_source": recommendation
                }
        except Exception as e:
            logger.error(f"Config generation failed: {e}")

        # Fallback
        fallback_rec = recommendation.copy()
        fallback_rec["x_axis"] = {"column": eff_x}
        fallback_rec["y_axis"] = {"column": eff_y}
        return self._create_basic_config(chart_df, fallback_rec)

    def _aggregate_data_for_chart(self, df: pd.DataFrame, x_col: str, y_col: str, 
                      chart_type: str, agg_func: str = "sum", 
                      sql_query: Optional[str] = None,
                      constraints: Optional[str] = None) -> pd.DataFrame:
        """
        Executes SQL for charts.
        UPDATED: Logic to prevent corrupting CTEs (WITH clauses) with naive WHERE injection.
        """
        import re
        import decimal
        
        if sql_query and self.db:
            try:
                full_query = sql_query.strip().rstrip(';')
                upper_sql = full_query.upper()
                
                # --- REQUESTED LOG: Identify Tables Used ---
                tables_found = re.findall(r'FROM\s+([a-zA-Z0-9_]+)', full_query, re.IGNORECASE)
                joins_found = re.findall(r'JOIN\s+([a-zA-Z0-9_]+)', full_query, re.IGNORECASE)
                all_tables = list(set(tables_found + joins_found))
                # Filter out SQL keywords that might match regex (rare but possible)
                sql_keywords = {"SELECT", "WHERE", "GROUP", "ORDER", "LIMIT", "WITH", "AS"}
                clean_tables = [t for t in all_tables if t.upper() not in sql_keywords]
                
                logger.info(f"   [Viz Tables] Visualization uses tables: {clean_tables}")
                
                # Security Check
                if any(x in upper_sql for x in ["DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER "]):
                     logger.warning("Unsafe SQL detected in visualization request.")
                     raise ValueError("Unsafe SQL")
                
                if " FROM DATASET" in upper_sql or " FROM 'DATASET'" in upper_sql:
                    logger.error(f"SQL query still uses placeholder table name: {full_query}")
                    return self._pandas_aggregation_fallback(df, x_col, y_col, chart_type, agg_func)

                # --- ROBUST CONSTRAINT INJECTION ---
                # Only inject constraints if the query is NOT a complex CTE (Starts with WITH)
                if constraints:
                    is_complex_cte = upper_sql.startswith("WITH")
                    
                    if not is_complex_cte:
                        norm_constraints = " ".join(constraints.split()).lower()
                        norm_query = " ".join(full_query.split()).lower()
                        
                        if norm_constraints not in norm_query:
                            where_match = re.search(r'\bWHERE\b', upper_sql)
                            if where_match:
                                full_query = full_query[:where_match.end()] + f" ({constraints}) AND " + full_query[where_match.end():]
                            else:
                                # Try inserting before GROUP BY, ORDER BY, LIMIT
                                keywords = [r'\bGROUP BY\b', r'\bORDER BY\b', r'\bLIMIT\b']
                                insertion_index = len(full_query)
                                for kw in keywords:
                                    match = re.search(kw, full_query, re.IGNORECASE)
                                    if match:
                                        insertion_index = match.start()
                                        break
                                
                                full_query = full_query[:insertion_index] + f" WHERE {constraints} " + full_query[insertion_index:]
                    else:
                        logger.info("Skipping constraint injection for CTE/Complex SQL (AI should handle filters).")

                logger.info(f"Executing Viz SQL: {full_query}")

                engine = self.db.get_bind()
                with engine.connect() as conn:
                    set_statement_timeout(conn)
                    result = conn.execute(text(full_query))
                    sql_df = pd.DataFrame(result.fetchall(), columns=result.keys())
                
                # Robust Decimal Conversion
                for col in sql_df.columns:
                    if sql_df[col].dtype == 'object':
                        try:
                            first_valid = sql_df[col].dropna().iloc[0] if not sql_df[col].dropna().empty else None
                            if isinstance(first_valid, decimal.Decimal):
                                sql_df[col] = sql_df[col].astype(float)
                        except Exception:
                            pass

                if not sql_df.empty:
                    return sql_df

            except Exception as e:
                logger.error(f"SQL Visualization Failed: {e}")

        return self._pandas_aggregation_fallback(df, x_col, y_col, chart_type, agg_func)

    def _inject_data_into_plotly_config(self, chart_df: pd.DataFrame, plotly_config: Dict[str, Any], 
                                      x_col: str, y_col: str, chart_type: str) -> Dict[str, Any]:
        """
        Injects real data into Plotly config.
        UPDATED: Robust Multi-Series/Dual-Axis Support. Matches trace names to DataFrame columns.
        """
        if "data" not in plotly_config:
            plotly_config["data"] = []

        if not plotly_config["data"]:
            plotly_config["data"].append({"type": chart_type})

        # Helper: Safe list conversion
        def safe_tolist(series):
            if series.empty: return []
            return [None if pd.isna(x) else (x.isoformat() if isinstance(x, pd.Timestamp) else x) for x in series.tolist()]

        # Helper: Robust column finder
        def find_col_in_df(target_name):
            if not target_name: return None
            # 1. Exact match
            if target_name in chart_df.columns: return target_name
            # 2. Case insensitive match
            for c in chart_df.columns:
                if c.lower() == target_name.lower(): return c
            # 3. Fuzzy match (if trace name contains column name or vice versa)
            for c in chart_df.columns:
                if c.lower() in target_name.lower() or target_name.lower() in c.lower():
                    return c
            return None

        # Determine Primary X Axis (Shared)
        actual_x_in_df = find_col_in_df(x_col)
        if not actual_x_in_df and len(chart_df.columns) > 0:
            actual_x_in_df = chart_df.columns[0] # Assume first col is X

        used_columns = {actual_x_in_df}

        # Iterate through traces to inject data
        for i, trace in enumerate(plotly_config["data"]):
            # Clean placeholders
            trace.pop("x", None)
            trace.pop("y", None)
            trace.pop("values", None)
            trace.pop("labels", None)
            
            # 1. Inject X Data
            if actual_x_in_df:
                if chart_type in ["pie", "treemap", "donut"]:
                    trace["labels"] = safe_tolist(chart_df[actual_x_in_df])
                else:
                    trace["x"] = safe_tolist(chart_df[actual_x_in_df])

            # 2. Inject Y Data (Smart Mapping)
            trace_name = trace.get("name", "")
            mapped_y_col = find_col_in_df(trace_name)
            
            # If no name match, and it's the first trace, use default Y
            if not mapped_y_col and i == 0:
                mapped_y_col = find_col_in_df(y_col)
                # If still null, pick 2nd col
                if not mapped_y_col and len(chart_df.columns) > 1:
                    mapped_y_col = chart_df.columns[1]
            
            # If no name match, and it's the second trace, try to find an unused numeric column
            if not mapped_y_col and i > 0:
                 remaining_cols = [c for c in chart_df.columns if c not in used_columns and pd.api.types.is_numeric_dtype(chart_df[c])]
                 if remaining_cols:
                     mapped_y_col = remaining_cols[0]

            if mapped_y_col:
                used_columns.add(mapped_y_col)
                # Set Name to actual column name for clarity
                trace["name"] = mapped_y_col
                
                if chart_type in ["pie", "treemap", "donut"]:
                    trace["values"] = safe_tolist(chart_df[mapped_y_col])
                else:
                    trace["y"] = safe_tolist(chart_df[mapped_y_col])

            # Horizontal Bar fix
            if chart_type == "horizontal_bar" or trace.get("orientation") == "h":
                trace["x"], trace["y"] = trace.get("y", []), trace.get("x", [])
            
            if "type" not in trace:
                trace["type"] = chart_type

        # Apply standard legend/label layout to prevent overlap
        self._apply_legend_layout(plotly_config, chart_df, x_col)

        return plotly_config

    @staticmethod
    def _apply_legend_layout(plotly_config: Dict[str, Any], df: pd.DataFrame = None, x_col: str = None):
        """Apply standard legend positioning and label handling to a raw Plotly config dict.

        Places legend at the top (just below chart title) to prevent overlap with x-axis labels.
        Rotates/truncates long x-axis labels when needed.
        """
        layout = plotly_config.setdefault("layout", {})

        layout["legend"] = {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 11},
        }

        xaxis_cfg = layout.get("xaxis", {})
        if x_col and df is not None and x_col in df.columns:
            unique_vals = df[x_col].nunique()
            max_label_len = int(df[x_col].astype(str).str.len().max()) if len(df) > 0 else 0

            if unique_vals > 6 or max_label_len > 15:
                xaxis_cfg["tickangle"] = -45

        bottom_margin = 60
        if xaxis_cfg.get("tickangle"):
            bottom_margin = 100

        margin = layout.get("margin", {})
        if isinstance(margin, dict):
            margin["b"] = max(margin.get("b", 0) or 0, bottom_margin)
            margin["t"] = max(margin.get("t", 0) or 0, 80)
        else:
            margin = {"b": bottom_margin, "t": 80}
        layout["margin"] = margin

        if xaxis_cfg:
            layout["xaxis"] = {**layout.get("xaxis", {}), **xaxis_cfg}

    def _pandas_aggregation_fallback(self, df: pd.DataFrame, x_col: str, y_col: str,
                                     chart_type: str, agg_func: str) -> pd.DataFrame:
        """
        Robust Pandas aggregation fallback when SQL fails.
        Handles GroupBy, Aggregations, Sorting, and Limits.
        """
        # 1. Validation & Setup
        if df is None or df.empty:
            return pd.DataFrame()
        
        # Normalize inputs
        chart_type = self._normalize_chart_type(chart_type)
        agg_func = agg_func.lower().strip() if agg_func else "sum"
        
        # 2. Handle Raw Data Charts (No Aggregation needed)
        # Scatter, Box, Histogram, and Table usually display raw distribution or specific points
        if chart_type in ['scatter', 'box', 'histogram', 'table', 'heatmap']:
            cols = []
            if x_col and x_col in df.columns: cols.append(x_col)
            if y_col and y_col in df.columns: cols.append(y_col)
            
            if cols:
                # Return limited raw data
                return df[cols].copy().head(1000)
            return df.head(100)

        # 3. Handle Aggregation Logic (Bar, Line, Pie, etc.)
        if x_col and x_col in df.columns:
            
            # CASE A: X and Y provided -> GroupBy X, Aggregate Y
            if y_col and y_col in df.columns:
                try:
                    # Type Check: If Y is not numeric, we can only COUNT
                    if not pd.api.types.is_numeric_dtype(df[y_col]) and agg_func in ['sum', 'mean', 'avg']:
                        agg_func = 'count'

                    # Perform GroupBy
                    grouper = df.groupby(x_col)[y_col]
                    
                    if agg_func == 'sum':
                        result = grouper.sum()
                    elif agg_func in ['mean', 'avg', 'average']:
                        result = grouper.mean()
                    elif agg_func == 'count':
                        result = grouper.count()
                    elif agg_func == 'min':
                        result = grouper.min()
                    elif agg_func == 'max':
                        result = grouper.max()
                    elif agg_func == 'median':
                        result = grouper.median()
                    else:
                        result = grouper.sum()

                    # Reset index to make x_col a column again
                    result = result.reset_index()
                    
                    # Sorting Logic
                    # Categorical/Nominal charts -> Sort by Metric (High to Low)
                    if chart_type in ['bar', 'horizontal_bar', 'pie', 'treemap', 'donut']:
                        result = result.sort_values(by=y_col, ascending=False)
                    # Temporal/Ordinal charts -> Sort by Dimension (Time/Order)
                    else:
                        result = result.sort_values(by=x_col, ascending=True)
                        
                    return result.head(100) # Limit rows for performance
                    
                except Exception as e:
                    logger.warning(f"Pandas aggregation fallback failed for {x_col}/{y_col}: {e}")
                    return df[[x_col, y_col]].head(100)

            # CASE B: Only X provided -> Value Counts (Frequency)
            else:
                try:
                    # Example: Bar chart of "Region" implies Count of Records per Region
                    result = df[x_col].value_counts().reset_index()
                    # Standardize column names for downstream plotting
                    result.columns = [x_col, 'count'] 
                    return result.head(50)
                except Exception:
                    return df[[x_col]].head(50)
        
        return df.select_dtypes(include=[np.number]).head(50)
    
    def create_visualization(self, df: pd.DataFrame, chart_type: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create enhanced visualization and return Plotly JSON data"""
        try:
            logger.info(f"Creating {chart_type} visualization with config: {config}")
            
            # Normalize chart type input
            normalized_chart_type = self._normalize_chart_type(chart_type)
            
            enhanced_config = {
                'title': config.get('title', f'{chart_type.title()} Chart'),
                'x': config.get('x'),
                'y': config.get('y'),
                'interactive': config.get('interactive', True),
                'responsive': config.get('responsive', True),
                **config
            }
            
            # Use the creator service
            return self.creator.create_visualization(df, normalized_chart_type, enhanced_config)
                
        except Exception as e:
            logger.error(f"Visualization creation failed for {chart_type}: {e}")
            return {
                "chart_type": "error",
                "chart_data": {"error": f"Visualization failed: {str(e)}"},
                "title": config.get('title', 'Chart'),
                "config": config
            }
    
    def _prepare_data_summary(self, df: pd.DataFrame, 
                            x_column: Optional[str], 
                            y_column: Optional[str]) -> Dict[str, Any]:
        """Prepare data summary for configuration"""
        # Ensure sample data is serializable (handles Timestamps, Decimals, etc.)
        raw_sample = df.head(3).to_dict('records') if len(df) > 0 else []
        safe_sample = json_extractor.make_data_serializable(raw_sample)

        summary = {
            "data_shape": df.shape,
            "available_columns": list(df.columns),
            "x_column_info": {},
            "y_column_info": {},
            "data_sample": safe_sample
        }
        
        if x_column and x_column in df.columns:
            summary["x_column_info"] = self._get_column_info(df, x_column)
        
        if y_column and y_column in df.columns:
            summary["y_column_info"] = self._get_column_info(df, y_column)
        
        return summary
    
    def _get_column_info(self, df: pd.DataFrame, column: str) -> Dict[str, Any]:
        """Get detailed information about a column"""
        if column not in df.columns:
            return {}
        
        col_data = df[column]
        
        # Ensure sample values are serializable (Crucial for Datetime columns)
        raw_sample = col_data.head(5).tolist()
        safe_sample = json_extractor.make_data_serializable(raw_sample)
        
        info = {
            "name": column,
            "dtype": str(col_data.dtype),
            "count": len(col_data),
            "missing": int(col_data.isnull().sum()),
            "sample_values": safe_sample
        }
    
        if pd.api.types.is_numeric_dtype(col_data):
            info.update({
                "type": "numeric",
                "min": float(col_data.min()),
                "max": float(col_data.max()),
                "mean": float(col_data.mean()),
                "std": float(col_data.std())
            })
        elif pd.api.types.is_datetime64_any_dtype(col_data):
            info.update({
                "type": "datetime",
                "min": col_data.min().isoformat() if not pd.isna(col_data.min()) else None,
                "max": col_data.max().isoformat() if not pd.isna(col_data.max()) else None
            })
        else:
            # Ensure top values are serializable
            raw_top = col_data.value_counts().head(3).to_dict()
            safe_top = json_extractor.make_data_serializable(raw_top)
            
            info.update({
                "type": "categorical",
                "unique_count": len(col_data.unique()),
                "top_values": safe_top
            })
        
        return info
    
    def _create_basic_config(self, df: pd.DataFrame,
                           recommendation: Dict[str, Any]) -> Dict[str, Any]:
        """Create basic configuration fallback"""
        chart_type = self._normalize_chart_type(recommendation.get("chart_type", ""))
        title = recommendation.get("title", "")
        
        x_axis = recommendation.get("x_axis") or {}
        y_axis = recommendation.get("y_axis") or {}
        x_column = x_axis.get("column", "") if isinstance(x_axis, dict) else ""
        y_column = y_axis.get("column", "") if isinstance(y_axis, dict) else ""
        
        config = {
            "chart_id": recommendation.get("chart_id", ""),
            "chart_type": chart_type,
            "title": title,
            "plotly_config": {
                "layout": {
                    "title": title,
                    "showlegend": True,
                    "plot_bgcolor": "white",
                    "paper_bgcolor": "white"
                }
            },
            "interactivity_features": {
                "tooltips": True,
                "zoom": True,
                "pan": True
            },
            "accessibility_features": {
                "alt_text": f"Chart showing {title}",
                "keyboard_navigable": True
            }
        }
        
        if chart_type == "line" and x_column and y_column:
            config["plotly_config"]["data"] = [{
                "type": "scatter",
                "mode": "lines+markers",
                "x": df[x_column].tolist() if x_column in df.columns else [],
                "y": df[y_column].tolist() if y_column in df.columns else [],
                "name": y_column
            }]
        elif chart_type == "bar" and x_column and y_column:
            config["plotly_config"]["data"] = [{
                "type": "bar",
                "x": df[x_column].tolist() if x_column in df.columns else [],
                "y": df[y_column].tolist() if y_column in df.columns else [],
                "name": y_column
            }]
        elif chart_type == "horizontal_bar" and x_column and y_column:
             config["plotly_config"]["data"] = [{
                "type": "bar",
                "x": df[y_column].tolist() if y_column in df.columns else [],
                "y": df[x_column].tolist() if x_column in df.columns else [],
                "orientation": 'h',
                "name": y_column
            }]
        elif chart_type == "scatter" and x_column and y_column:
            config["plotly_config"]["data"] = [{
                "type": "scatter",
                "mode": "markers",
                "x": df[x_column].tolist() if x_column in df.columns else [],
                "y": df[y_column].tolist() if y_column in df.columns else [],
                "name": f"{x_column} vs {y_column}"
            }]

        self._apply_legend_layout(config.get("plotly_config", {}), df, x_column)

        return config
    
    def _design_interactivity_features(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Design interactive features for visualizations"""
        return {
            "basic_interactions": {
                "hover_tooltips": True,
                "click_selection": True,
                "zoom_pan": True,
                "reset_view": True
            },
            "advanced_interactions": {
                "cross_filtering": len(df.columns) >= 2,
                "drill_down": len(df) > 100,
                "data_export": True,
                "annotation": True
            },
            "real_time_features": {
                "auto_refresh": False,
                "live_updates": False,
                "streaming_data": False
            },
            "user_customization": {
                "chart_type_switching": True,
                "color_palette_selection": True,
                "data_filtering": True,
                "view_saving": True
            }
        }
    
    def _design_accessibility_features(self) -> Dict[str, Any]:
        """Design accessibility features"""
        return {
            "visual_accessibility": {
                "high_contrast_mode": True,
                "color_blind_friendly": True,
                "font_size_adjustment": True,
                "reduced_motion": True
            },
            "assistive_technology": {
                "screen_reader_support": True,
                "keyboard_navigation": True,
                "aria_labels": True,
                "focus_indicators": True
            },
            "cognitive_accessibility": {
                "simplified_view": True,
                "consistent_layout": True,
                "clear_labels": True,
                "progressive_disclosure": True
            }
        }
    
    def _design_responsive_layouts(self) -> Dict[str, Any]:
        """Design responsive layouts for different devices"""
        return {
            "breakpoints": {
                "mobile": {"max_width": 768, "columns": 1, "chart_size": "small"},
                "tablet": {"min_width": 769, "max_width": 1024, "columns": 2, "chart_size": "medium"},
                "desktop": {"min_width": 1025, "columns": 3, "chart_size": "large"},
                "large_desktop": {"min_width": 1440, "columns": 4, "chart_size": "xlarge"}
            },
            "responsive_behaviors": {
                "chart_resizing": True,
                "layout_reflow": True,
                "feature_adaptation": {
                    "mobile": {"simplify_tooltips": True, "reduce_animations": True},
                    "desktop": {"enable_advanced_features": True}
                }
            },
            "adaptive_charts": {
                "chart_type_switching": {
                    "mobile": {"complex_charts": "simplified_version"},
                    "desktop": {"simplified_charts": "full_version"}
                }
            }
        }
    
    def _design_performance_optimizations(self) -> Dict[str, Any]:
        """Design performance optimizations"""
        return {
            "rendering_optimizations": {
                "virtual_scrolling": True,
                "lazy_loading": True,
                "progressive_rendering": True,
                "canvas_rendering": True
            },
            "data_optimizations": {
                "data_sampling": True,
                "aggregation_preprocessing": True,
                "caching_strategy": "intelligent",
                "compression": True
            },
            "network_optimizations": {
                "request_batching": True,
                "payload_compression": True,
                "cdn_hosting": True,
                "cache_headers": True
            },
            "memory_optimizations": {
                "garbage_collection": True,
                "object_pooling": True,
                "memory_monitoring": True
            }
        }
    
    def _analyze_chart_types(self, recommendations: List[Dict[str, Any]]) -> Dict[str, int]:
        """Analyze distribution of chart types"""
        chart_counts = {}
        
        for rec in recommendations:
            chart_type = rec.get("chart_type", "unknown")
            chart_counts[chart_type] = chart_counts.get(chart_type, 0) + 1
        
        return chart_counts
    
    def _get_fallback_visualizations(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Fallback visualizations when advanced analysis fails"""
        recommendations = self._generate_generic_recommendations(df, "analyst")
        
        return {
            "visualization_strategy": {
                "narrative_flow": "basic_analysis",
                "chart_groupings": {"basic_charts": [r.get("chart_id", "") for r in recommendations]}
            },
            "chart_recommendations": recommendations,
            "visualization_configurations": [],
            "interactivity_features": {"basic_interactions": {"hover_tooltips": True}},
            "accessibility_considerations": {},
            "responsive_design": {},
            "performance_optimizations": {},
            "analysis_summary": {
                "total_recommendations": len(recommendations),
                "chart_types_distribution": self._analyze_chart_types(recommendations),
                "generated_at": datetime.utcnow().isoformat()
            }
        }
    
    async def create_advanced_visualizations(self, df: pd.DataFrame,
                                           visualization_configs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Create actual visualizations from configurations"""
        visualizations = []
        
        for config in visualization_configs[:4]:
            try:
                viz = await self._create_single_visualization(df, config)
                if viz:
                    visualizations.append(viz)
            except Exception as e:
                logger.debug(f"Failed to create visualization for {config.get('chart_id')}: {e}")
                continue
        
        return visualizations

    async def _create_single_visualization(self, df: pd.DataFrame,
                                     config: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Create a single visualization from configuration with Robust Fallback
        UPDATED: Validates data presence before returning.
        """
        # Ensure we use the normalized type
        chart_type = self._normalize_chart_type(config.get("chart_type", ""))
        plotly_config = config.get("plotly_config", {})
        
        try:
            fig = None
            used_fallback = False
            
            # 1. Try using the AI-generated (and now hydrated) config
            if plotly_config.get("data") and plotly_config.get("layout"):
                # Validate that data actually exists in the trace
                has_data = False
                for trace in plotly_config["data"]:
                    # Check if standard keys have data
                    if ('x' in trace and trace['x'] and len(trace['x']) > 0) or \
                       ('y' in trace and trace['y'] and len(trace['y']) > 0) or \
                       ('values' in trace and trace['values'] and len(trace['values']) > 0):
                        has_data = True
                        break
                
                if has_data:
                    fig = go.Figure(data=plotly_config["data"], layout=plotly_config["layout"])

            # 2. Fallback: If AI config is empty or missing data, use deterministic generation
            if not fig:
                used_fallback = True
                logger.info(f"Using deterministic fallback for chart: {config.get('title')}")
                
                # Extract columns from the recommendation source (which we normalized in _create_single_visualization_config)
                rec_source = config.get("recommendation_source", {})
                
                chart_config = {
                    "type": chart_type,
                    "title": config.get("title", ""),
                    "x": rec_source.get("x_axis", {}).get("column"),
                    "y": rec_source.get("y_axis", {}).get("column")
                }
                
                result = self.create_visualization(df, chart_type, chart_config)
                
                if result.get("chart_type") == "plotly":
                    fig_data = result["chart_data"]
                    # Handle both serialized dicts and raw dicts
                    if isinstance(fig_data, str):
                        fig_data = json.loads(fig_data)
                    fig = go.Figure(data=fig_data.get("data", []), layout=fig_data.get("layout", {}))
                else:
                    # If create_visualization returns non-plotly (e.g. table fallback), return it directly
                    return result
            
            # 3. Serialization
            if fig:
                chart_dict = json_extractor.make_data_serializable(fig.to_dict())
                
                return {
                    "chart_id": config.get("chart_id", ""),
                    "chart_type": chart_type,
                    "title": config.get("title", ""),
                    "visualization_data": chart_dict,
                    "config": {
                        "interactive": True,
                        "responsive": True,
                        "exportable": True,
                        "generated_by": "fallback" if used_fallback else "ai_config"
                    },
                    "metadata": {
                        "created_at": datetime.utcnow().isoformat(),
                        "data_points": len(df),
                        "chart_complexity": config.get("complexity_level", "medium")
                    }
                }
            return None
            
        except Exception as e:
            logger.error(f"Chart creation failed for {chart_type}: {e}")
            return None