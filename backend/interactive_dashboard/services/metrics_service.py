# services/metrics_service.py

import re
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from sqlalchemy import text

from utils.watsonx import ai_service
from utils.logger import logger
from utils.dataframe_utils import dataframe_utils
from ..db_utils import set_statement_timeout
from ..formula_engine import FormulaEngine
from .data_schema_service import DataSchemaUnderstandingService
import time
from ..prompts import (
    ADVANCED_METRICS_DISCOVERY_PROMPT,
    PREDICTIVE_ANALYTICS_PROMPT,
    CONTEXTUAL_INSIGHT_PROMPT,
    BATCH_METRIC_CONTEXT_PROMPT,
    SQL_KPI_FIX_PROMPT
)

class MetricsService:
    def __init__(self, db=None):
        self.metric_cache = {}
        self.formula_engine = FormulaEngine()
        self.db = db
        self.schema_service = DataSchemaUnderstandingService()
        self.dataframe_utils = dataframe_utils
        
    async def perform_advanced_metrics_analysis(self, df: pd.DataFrame,
                                              schema_result: Dict[str, Any],
                                              user_requirements: Optional[str] = None,
                                              table_names: Optional[List[str]] = None,
                                              constraints: Optional[str] = None,
                                              data_profile: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Perform metric analysis.
        Now accepts 'constraints' to ensure SQL KPIs respect user filters.
        Now accepts 'data_profile' to give AI full statistical context.
        """
        t_start = time.time()
        try:
            cleaned_df = self.dataframe_utils.clean_dataframe(df)
            
            schema_info = schema_result.get("schema", {})
            domain = schema_info.get("domain", "general")
            key_columns = schema_info.get("key_columns", [])
            
            metric_columns = [col['name'] for col in key_columns if col.get('role') == 'metric']
            dimension_columns = [col['name'] for col in key_columns if col.get('role') == 'dimension']
            temporal_columns = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
            
            stats = self.dataframe_utils.get_dataset_statistics(cleaned_df)
            sample_stats = stats.get("numeric_summary", {})

            kpis = await self._generate_advanced_kpis(
                cleaned_df, domain, metric_columns, dimension_columns, 
                temporal_columns, sample_stats, user_requirements, table_names, constraints,
                data_profile=data_profile
            )
            
            logger.info(f"Generated {len(kpis)} KPIs from AI analysis")

            if not kpis:
                logger.warning("No AI KPIs generated, using fallback")
                kpis = self._generate_basic_kpis_fallback(cleaned_df, domain)

            # Calculate actual values using isolated DB connections with retry
            primary_table = table_names[0] if table_names else None

            logger.info(f"Calculating {len(kpis)} KPIs via SQL with retry")
            calculated_kpis = await self.calculate_kpi_values(
                cleaned_df, kpis, table_name=primary_table, constraints=constraints
            )
            
            # --- Filter out KPIs with zero, None, or non-numeric values before truncation ---
            def _has_meaningful_value(kpi):
                val = kpi.get("calculated_value")
                if val is None:
                    return False
                try:
                    return float(val) != 0.0
                except (ValueError, TypeError):
                    return False

            calculated_kpis = [k for k in calculated_kpis if _has_meaningful_value(k)]

            # --- OPTIMIZATION: Strict Limit & Field Whitelist ---
            calculated_kpis = calculated_kpis[:8]

            KEYS_TO_KEEP = {
                "name", "description", "category", "visualization_type",
                "calculated_value", "source_table", "value_formatted", "trend", "unit",
                "sql_query", "priority", "priority_score"
            }

            minified_kpis = []
            for kpi in calculated_kpis:
                clean_kpi = {k: v for k, v in kpi.items() if k in KEYS_TO_KEEP}
                minified_kpis.append(clean_kpi)

            elapsed_ms = int((time.time() - t_start) * 1000)
            logger.info(f"Metrics analysis complete, {len(minified_kpis)} KPIs in {elapsed_ms}ms")

            metric_correlations = self._analyze_metric_correlations(cleaned_df, calculated_kpis)
            simple_correlations = [
                {"metric_a": c["metric_a"], "metric_b": c["metric_b"], "strength": c["strength"]}
                for c in metric_correlations[:5]
            ]

            return {
                "kpis": minified_kpis,
                "metric_categories": self._categorize_metrics(minified_kpis),
                "metric_correlations": simple_correlations,
                "metric_summary": {
                    "total_kpis": len(minified_kpis),
                    "calculated_at": datetime.utcnow().isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Advanced metrics analysis failed: {e}")
            return self._get_fallback_metrics(df)

    async def perform_holistic_analysis(self, df: pd.DataFrame, schema_result: Dict[str, Any], metrics_analysis: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "strategic_business_insights": await self._generate_strategic_business_insights(df, schema_result, metrics_analysis),
            "predictive_insights": await self._generate_predictive_insights(df),
            "anomaly_detection": await self._detect_anomalies(df, metrics_analysis),
            "comprehensive_data_quality": await self._assess_comprehensive_data_quality(df),
            "dataset_statistics": self._get_statistical_summary(df)
        }

    async def _generate_strategic_business_insights(
        self, 
        df: pd.DataFrame, 
        schema_result: Dict[str, Any],
        metrics_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate strategic business insights using AI.
        UPDATED: More robust parsing to ensure insights are returned even on key mismatch.
        """
        try:
            domain = schema_result.get("schema", {}).get("domain", "general")
            metrics = metrics_analysis.get("kpis", [])
            
            # Prepare rich context for the AI
            metrics_context_list = []
            for m in metrics[:10]:
                val = m.get('value_formatted', m.get('calculated_value', 0))
                metrics_context_list.append(f"- {m.get('name')}: {val} (Category: {m.get('category', 'General')})")

            # Fallback if no metrics
            if not metrics_context_list:
                metrics_context_list.append("No calculated metrics available. Analyze general data patterns.")

            metrics_block = "\n".join(metrics_context_list)
            
            # Prompt asks for plain-text numbered bullet points
            prompt = (
                f"You are a strategic business analyst for the {domain} domain.\n"
                f"Analyze the following Key Performance Indicators (KPIs):\n"
                f"{metrics_block}\n\n"
                f"Provide 3 to 5 high-value strategic insights as concise bullet points.\n"
                f"Each bullet should be a single plain-text sentence that references specific numbers from the KPIs.\n"
                f"Include concrete values, percentages, or trends. Be direct and actionable.\n\n"
                f"Return the output as a valid JSON object with a key 'key_insights' containing a list of strings.\n"
                f"Example: {{\"key_insights\": [\"Q1 sales are AED 12M; March AR is AED 5.85M, roughly half a quarter's revenue.\", \"DSO at 44 days is acceptable but needs monitoring.\"]}}"
            )

            response = ai_service.generate_response(prompt, "metric_context_batch")
            result_data = ai_service.extract_json_from_output(response)
            logger.info(f"LLM output for metric_context_batch: {json.dumps(result_data, default=str)[:2000]}")

            insights = []

            # --- ROBUST PARSING LOGIC ---
            # Case 1: Result is a Dict with 'key_insights' (Ideal)
            if isinstance(result_data, dict) and "key_insights" in result_data:
                insights = result_data["key_insights"]

            # Case 2: Result is a List directly
            elif isinstance(result_data, list):
                insights = result_data

            # Case 3: Result is a Dict with other keys containing lists
            elif isinstance(result_data, dict):
                for key, val in result_data.items():
                    if isinstance(val, list):
                        insights = val
                        break

            # Normalize: convert any dict-style insights to plain strings
            valid_insights = []
            for item in insights:
                if isinstance(item, str) and item.strip():
                    valid_insights.append(item.strip())
                elif isinstance(item, dict):
                    # Handle legacy dict format - extract text
                    text = (
                        item.get("business_context")
                        or item.get("insight")
                        or item.get("description")
                        or item.get("title", "")
                    )
                    if text.strip():
                        valid_insights.append(text.strip())

            logger.info(f"Generated {len(valid_insights)} valid strategic insights")

            # --- FALLBACK IF EMPTY ---
            if not valid_insights and metrics:
                top_metric = metrics[0]
                valid_insights.append(
                    f"The {top_metric.get('name')} is currently at {top_metric.get('value_formatted')}. This is a key driver for the dataset."
                )

            recommendations = []
            if valid_insights:
                recommendations = self._generate_recommendations_from_insights(valid_insights)
            
            return {
                "key_insights": valid_insights,
                "strategic_recommendations": recommendations,
                "insight_generation_method": "ai_context_analysis_v2",
                "total_insights_generated": len(valid_insights)
            }
            
        except Exception as e:
            logger.error(f"Strategic insight generation failed: {e}", exc_info=True)
            # Return empty structure rather than crashing flow
            return {"key_insights": [], "strategic_recommendations": []}

    async def _generate_predictive_insights(self, df: pd.DataFrame, forecast_periods: int = 12) -> Dict[str, Any]:
        """Generate predictive insights and forecasts"""
        predictions = {}
        forecasts = {}
        model_metrics = {}
        
        dataset_stats = self.dataframe_utils.get_dataset_statistics(df)
        numeric_cols = dataset_stats.get("numeric_columns", [])
        
        for col in numeric_cols[:3]:
            try:
                if len(df) > 10:
                    forecast_values, confidence_intervals = self._simple_forecast(df[col], forecast_periods)
                    forecasts[col] = {
                        "forecast_values": forecast_values.tolist(),
                        "confidence_intervals": confidence_intervals,
                        "forecast_periods": forecast_periods,
                        "last_actual_value": float(df[col].iloc[-1]) if len(df) > 0 else 0
                    }
                    if len(df) > 20:
                        train_size = int(len(df) * 0.8)
                        train_data = df[col].iloc[:train_size]
                        test_data = df[col].iloc[train_size:]
                        
                        if len(train_data) > 0 and len(test_data) > 0:
                            predicted = self._simple_predict(train_data, len(test_data))
                            accuracy = self._calculate_forecast_accuracy(test_data.values, predicted)
                            model_metrics[col] = accuracy
            except Exception as e:
                logger.debug(f"Forecast failed for {col}: {e}")
                continue
        
        return {
            "predictions": predictions,
            "forecasts": forecasts,
            "model_accuracy": model_metrics,
            "forecast_horizon": forecast_periods,
            "predictive_insights": self._generate_predictive_insights_text(forecasts),
            "model_used": "ensemble"
        }

    async def _detect_anomalies(self, df: pd.DataFrame, metrics_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Detect anomalies in the data"""
        anomalies = []
        dataset_stats = self.dataframe_utils.get_dataset_statistics(df)
        numeric_cols = dataset_stats.get("numeric_columns", [])
        
        for col in numeric_cols[:5]:
            try:
                if len(df[col]) > 10:
                    Q1 = df[col].quantile(0.25)
                    Q3 = df[col].quantile(0.75)
                    IQR = Q3 - Q1
                    
                    lower_bound = Q1 - 1.5 * IQR
                    upper_bound = Q3 + 1.5 * IQR
                    
                    outlier_mask = (df[col] < lower_bound) | (df[col] > upper_bound)
                    outlier_count = outlier_mask.sum()
                    
                    if outlier_count > 0:
                        anomalies.append({
                            "column": col,
                            "anomaly_count": int(outlier_count),
                            "anomaly_percentage": float(outlier_count / len(df) * 100),
                            "anomaly_values": df[col][outlier_mask].tolist(),
                            "detection_method": "IQR",
                            "business_impact": self._assess_anomaly_impact(col, outlier_count)
                        })
            except Exception:
                continue
        
        return {
            "total_anomalies_detected": len(anomalies),
            "anomaly_details": anomalies,
            "anomaly_summary": self._generate_anomaly_summary(anomalies)
        }

    async def _assess_comprehensive_data_quality(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Comprehensive data quality assessment using Schema Service"""
        try:
            return self.schema_service.assess_data_quality(df)
        except Exception as e:
            logger.error(f"Data quality assessment failed: {e}")
            return {"overall_score": 0, "issues": {"error": str(e)}}

    def _get_statistical_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Get comprehensive statistical summary"""
        summary = {
            "overall": {
                "total_rows": len(df),
                "total_columns": len(df.columns),
                "total_cells": df.size,
                "missing_cells": int(df.isnull().sum().sum())
            }
        }
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            summary["numeric_summary"] = df[numeric_cols].describe().to_dict()
        
        categorical_cols = df.select_dtypes(include=['object']).columns
        if len(categorical_cols) > 0:
            summary["categorical_summary"] = {}
            for col in categorical_cols[:3]:
                summary["categorical_summary"][col] = {
                    "unique_count": len(df[col].unique()),
                    "top_value": df[col].mode().iloc[0] if not df[col].mode().empty else None,
                    "missing_count": int(df[col].isnull().sum())
                }
        return summary

    def get_basic_analysis_fallback(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Provides the full fallback structure for basic analysis."""
        return {
            "dashboard_metadata": {
                "name": "Basic Data Analysis Dashboard",
                "generated_at": datetime.utcnow().isoformat(),
                "data_shape": df.shape,
                "total_records": len(df)
            },
            "schema_analysis": {"schema": {"domain": "general", "key_columns": []}},
            "enhanced_metrics": {"kpis": self._generate_basic_kpis_fallback(df, "general")},
            "advanced_visualizations": {"chart_recommendations": []},
            "strategic_business_insights": {"key_insights": []},
            "predictive_insights": {},
            "anomaly_detection": {},
            "comprehensive_data_quality": self.schema_service.assess_data_quality(df),
            "dataset_statistics": self.dataframe_utils.get_dataset_statistics(df),
            "columns_info": {
                "names": list(df.columns),
                "types": dict(df.dtypes.astype(str)),
                "sample_data": self.dataframe_utils.clean_dataframe(df.head(5)).to_dict('records') 
            }
        }

    # --- Prediction & Anomaly Helpers (Moved from Service) ---

    def _simple_forecast(self, series: pd.Series, periods: int = 12):
        if len(series) < 2:
            return np.array([series.iloc[-1] if len(series) > 0 else 0] * periods), []
        try:
            x = np.arange(len(series))
            y = series.values
            mask = ~np.isnan(y)
            x_clean = x[mask]
            y_clean = y[mask]
            if len(x_clean) < 2:
                return np.array([y_clean[0] if len(y_clean) > 0 else 0] * periods), []
            
            coeffs = np.polyfit(x_clean, y_clean, 1)
            future_x = np.arange(len(series), len(series) + periods)
            forecast = coeffs[0] * future_x + coeffs[1]
            residuals = y_clean - (coeffs[0] * x_clean + coeffs[1])
            std_residual = np.std(residuals)
            confidence_intervals = {
                "lower": (forecast - 1.96 * std_residual).tolist(),
                "upper": (forecast + 1.96 * std_residual).tolist()
            }
            return forecast, confidence_intervals
        except Exception as e:
            logger.debug(f"Forecast error: {e}")
            last_value = series.iloc[-1] if len(series) > 0 else 0
            return np.array([last_value] * periods), []

    def _simple_predict(self, train_data: pd.Series, periods: int):
        if len(train_data) < 2:
            return np.array([train_data.iloc[-1] if len(train_data) > 0 else 0] * periods)
        window = min(5, len(train_data))
        last_avg = train_data.iloc[-window:].mean()
        return np.array([last_avg] * periods)

    def _calculate_forecast_accuracy(self, actual: np.ndarray, predicted: np.ndarray):
        if len(actual) == 0 or len(predicted) == 0:
            return {"mae": 0, "rmse": 0, "mape": 0}
        min_len = min(len(actual), len(predicted))
        actual = actual[:min_len]
        predicted = predicted[:min_len]
        mae = np.mean(np.abs(actual - predicted))
        rmse = np.sqrt(np.mean((actual - predicted) ** 2))
        mask = actual != 0
        if mask.any():
            mape = np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])) * 100
        else:
            mape = 0
        return {"mae": float(mae), "rmse": float(rmse), "mape": float(mape), "accuracy_score": max(0, 100 - mape)}

    def _generate_predictive_insights_text(self, forecasts: Dict[str, Any]) -> List[str]:
        insights = []
        for metric, forecast_data in forecasts.items():
            forecast_values = forecast_data.get("forecast_values", [])
            if len(forecast_values) >= 2:
                first = forecast_values[0]
                last = forecast_values[-1]
                growth = ((last - first) / first * 100) if first != 0 else 0
                direction = "increase" if growth > 0 else "decrease"
                insights.append(f"{metric} is forecasted to {direction} by {abs(growth):.1f}% over the next {len(forecast_values)} periods")
        return insights

    def _assess_anomaly_impact(self, column: str, anomaly_count: int) -> str:
        if anomaly_count == 0: return "No anomalies detected"
        elif anomaly_count <= 5: return f"{anomaly_count} minor anomalies - monitor for patterns"
        elif anomaly_count <= 20: return f"{anomaly_count} significant anomalies - investigate root causes"
        else: return f"{anomaly_count} critical anomalies - immediate attention required"

    def _generate_anomaly_summary(self, anomalies: List[Dict[str, Any]]) -> str:
        total = len(anomalies)
        if total == 0: return "No anomalies detected in the data"
        critical = sum(1 for a in anomalies if a.get("anomaly_percentage", 0) > 10)
        return f"Detected {total} columns with anomalies.\n{critical} columns have >10% anomaly rate requiring attention."

    def _generate_recommendations_from_insights(self, insights: List[Any]) -> List[Dict[str, Any]]:
        recommendations = []
        for insight in insights[:3]:
            if isinstance(insight, str):
                recommendation = {
                    "title": "Strategic Action",
                    "description": f"Based on insight: {insight}",
                    "action_items": [
                        "Review the related metrics weekly",
                        "Set improvement targets based on this insight",
                        "Analyze underlying drivers"
                    ],
                    "expected_outcome": "Improved business performance",
                    "timeframe": "30 days",
                    "priority": "medium"
                }
            else:
                metric = insight.get("metric", "Business Area")
                explanation = insight.get("business_context") or insight.get("explanation") or insight.get("description") or "Potential impact on business."
                recommendation = {
                    "title": f"Action for {metric}",
                    "description": f"Based on insight: {explanation}",
                    "action_items": [
                        f"Review {metric} performance weekly",
                        f"Set targets for {metric} improvement",
                        f"Analyze drivers affecting {metric}"
                    ],
                    "expected_outcome": f"Improved {metric} performance",
                    "timeframe": "30 days",
                    "priority": insight.get("priority", "medium")
                }
            recommendations.append(recommendation)
        return recommendations

    async def _generate_advanced_kpis(self, df: pd.DataFrame, domain: str,
                                    metric_columns: List[str], dimension_columns: List[str],
                                    temporal_columns: List[str], sample_stats: Dict[str, Any],
                                    user_requirements: Optional[str] = None,
                                    table_names: Optional[List[str]] = None,
                                    constraints: Optional[str] = None,
                                    data_profile: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Generates KPIs with Full Schema awareness and Cross-Table Context.
        """
        try:
            planned_kpis = []
            table_name = table_names[0] if table_names else "dataset"
            
            # STEP 1: PLANNING
            if user_requirements:
                planned_kpis = await self._plan_kpis_from_query(
                    user_requirements, 
                    list(df.columns), 
                    domain
                )
            
            if not planned_kpis:
                planned_kpis = ["Total Record Count", "Key Metric Sum"]

            # STEP 2: Generate Schema Context
            current_schema_details = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                sample_vals = []
                non_null_vals = df[col].dropna()
                
                if len(non_null_vals) > 0:
                    if pd.api.types.is_datetime64_any_dtype(df[col]):
                        sample_vals = non_null_vals.head(3).dt.strftime('%Y-%m-%d').tolist()
                    else:
                        sample_vals = non_null_vals.head(3).tolist()
                
                sample_str = str([str(v) for v in sample_vals]) if sample_vals else "[]"
                unique_count = df[col].nunique()
                
                stats_info = ""
                if pd.api.types.is_numeric_dtype(df[col]) and not df[col].empty:
                    stats_info = f" | Range: [{df[col].min():.2f}, {df[col].max():.2f}]"
                
                current_schema_details.append(
                    f"Column: {col} | Type: {dtype} | Unique: {unique_count}{stats_info} | Samples: {sample_str}"
                )
            
            detailed_schema = "\n".join(current_schema_details)
            
            # --- NEW: Inject Data Summary JSON ---
            data_stats_context = ""
            if data_profile:
                data_stats_context = f"\n\nDATA STATISTICS SUMMARY (JSON):\n{json.dumps(data_profile, indent=2)}"

            # --- CRITICAL FIX: Explicit Cross-Reference Schema & Logic for Correct Calculations ---
            cross_table_context = """
            CRITICAL TABLE RELATIONSHIPS & CALCULATION RULES:
            
            1. 'invoices' Table: Contains SALES history (Both Paid and Open).
               - Columns: id, customer_id, invoice_date, total_amount
               - RULE: When calculating DSO Denominator (Total Credit Sales), use ALL invoices in period, NOT just 'Open' ones.
            2. 'accounts_receivable' Table: Contains OUTSTANDING DEBT (Daily Snapshots).
               - Columns: id, customer_id, billing_date, outstanding_amount, snapshot_date
               - RULE: For "Current" metrics, ALWAYS filter by `snapshot_date = (SELECT MAX(snapshot_date) FROM accounts_receivable)`.
            3. 'customers' Table:
               - Columns: id, name, payment_terms_days
            
            SQL MATH RULES (PREVENT 0.0 RESULT):
            - Postgres performs integer division if inputs are integers (e.g., 100/200 = 0).
            - FIX: You MUST cast the numerator to NUMERIC. 
            - Example: `(a::NUMERIC / NULLIF(s, 0)) * 90`
            """

            schema_summary = (
                f"ACTUAL POSTGRES TABLE SCHEMA for '{table_name}':\n"
                f"{detailed_schema}\n"
                f"{cross_table_context}\n"
                f"{data_stats_context}\n"
            )
            
            # PASS CONSTRAINTS TO PROMPT
            from ..prompts import ADVANCED_METRICS_DISCOVERY_PROMPT
            prompt = ADVANCED_METRICS_DISCOVERY_PROMPT.format(
                domain=domain,
                user_requirements=user_requirements or "General Business Health",
                planned_kpis=json.dumps(planned_kpis),
                table_name=table_name,
                constraints=constraints or "No specific filters",
                schema_summary=schema_summary
            )
            
            response = ai_service.generate_response(prompt, "advanced_metrics_discovery")
            kpi_result = ai_service.extract_json_from_output(response)
            logger.info(f"LLM output for advanced_metrics_discovery: {json.dumps(kpi_result, default=str)[:2000]}")

            all_kpis = []
            if kpi_result and isinstance(kpi_result, dict):
                categories = kpi_result.get("kpi_categories", {})
                for category_name, category_kpis in categories.items():
                    if isinstance(category_kpis, list):
                        for kpi in category_kpis:
                            if not kpi.get("name"): continue
                            
                            sql_query = kpi.get("sql_query", "")
                            if sql_query and not sql_query.strip().endswith(';'):
                                sql_query = sql_query.strip() + ';'
                            priority_str = kpi.get("priority", "medium").lower()
                            priority_score = {"high": 3, "medium": 2, "low": 1}.get(priority_str, 2)
                            enhanced_kpi = {
                                "name": kpi.get("name"),
                                "description": kpi.get("description", ""),
                                "formula": kpi.get("formula", ""),
                                "sql_query": sql_query,
                                "category": category_name,
                                "business_context": kpi.get("business_context", ""),
                                "priority": priority_str,
                                "priority_score": priority_score,
                                "target_range": kpi.get("target_range", {}),
                                "visualization_type": kpi.get("visualization_type", "big_number"),
                                "unit": kpi.get("unit", ""),
                                "source_table": table_name
                            }
                            all_kpis.append(enhanced_kpi)
            
            return all_kpis
            
        except Exception as e:
            logger.error(f"Advanced KPI generation failed: {e}")
            return []

    def _inject_constraints(self, sql: str, constraints: str, kpi_name: str) -> str:
        """Inject WHERE constraints into SQL if not already present."""
        norm_constraints = " ".join(constraints.split()).lower()
        norm_query = " ".join(sql.split()).lower()

        if norm_constraints in norm_query:
            return sql

        upper_sql = sql.upper()
        if "WITH " in upper_sql:
            logger.info(f"Skipping constraint injection for complex CTE KPI: {kpi_name}")
            return sql

        if "WHERE" in upper_sql:
            return re.sub(r'WHERE', f"WHERE ({constraints}) AND", sql, count=1, flags=re.IGNORECASE)

        match = re.search(r'(GROUP BY|ORDER BY|LIMIT)', sql, re.IGNORECASE)
        if match:
            pos = match.start()
            return sql[:pos] + f" WHERE {constraints} " + sql[pos:]

        return f"{sql} WHERE {constraints}"

    def _execute_sql_isolated(self, sql: str) -> list:
        """Execute SQL using an isolated connection with statement timeout."""
        logger.info(f"Executing KPI SQL (isolated): {sql}")
        engine = self.db.get_bind()
        with engine.connect() as conn:
            set_statement_timeout(conn)
            result = conn.execute(text(sql))
            return result.fetchall()

    def _try_fix_sql_with_llm(self, sql: str, error: str) -> Optional[str]:
        """Ask LLM to fix a failed SQL query. Returns corrected SQL or None."""
        try:
            prompt = SQL_KPI_FIX_PROMPT.format(sql_query=sql, error=str(error)[:500])
            fixed = ai_service.generate_response(prompt, "sql_kpi_fix")
            fixed = fixed.replace("```sql", "").replace("```", "").strip().rstrip(";")
            logger.info(f"LLM output for sql_kpi_fix: {fixed}")
            if fixed and fixed.upper().startswith("SELECT"):
                return fixed
        except Exception as e:
            logger.warning(f"LLM SQL fix failed: {e}")
        return None

    async def calculate_kpi_values(self, df: pd.DataFrame, kpis: List[Dict[str, Any]],
                                 table_name: str = None, constraints: str = None) -> List[Dict[str, Any]]:
        """
        Calculates KPI values using isolated DB connections with statement timeout.
        Retries failed SQL once via LLM error correction before falling back to formula engine.
        """
        logger.info(f"Calculating {len(kpis)} KPI values for table \"{table_name or 'dataset'}\"")
        calculated_kpis = []

        for kpi in kpis:
            kpi_name = kpi.get("name", "Unknown KPI")
            value = 0
            calculation_method = "unknown"

            try:
                sql_query = kpi.get("sql_query")
                formula = kpi.get("formula")

                # PRIORITY 1: SQL execution on DB via isolated connection
                if sql_query and self.db:
                    clean_sql = sql_query.strip().rstrip(";")

                    # Inject WHERE constraints for non-CTE queries
                    if constraints:
                        clean_sql = self._inject_constraints(clean_sql, constraints, kpi_name)

                    # First attempt
                    t0 = time.time()
                    first_error = None
                    try:
                        rows = self._execute_sql_isolated(clean_sql)
                        elapsed = int((time.time() - t0) * 1000)
                        logger.info(f"SQL executed for \"{kpi_name}\" in {elapsed}ms")

                        if rows and len(rows[0]) > 0:
                            # Pick last column when multi-column (e.g. SELECT category, SUM(amount))
                            # because the metric/aggregated value is always the last column
                            raw_val = rows[0][-1] if len(rows[0]) > 1 else rows[0][0]
                            value = raw_val if raw_val is not None else 0
                        calculation_method = "sql_database_execution"

                    except Exception as sql_err:
                        elapsed = int((time.time() - t0) * 1000)
                        first_error = sql_err
                        logger.warning(f"SQL failed for \"{kpi_name}\" in {elapsed}ms: {sql_err}")

                    # Retry once with LLM fix if first attempt failed
                    if first_error is not None:
                        t1 = time.time()
                        fixed_sql = self._try_fix_sql_with_llm(clean_sql, str(first_error))
                        if fixed_sql:
                            try:
                                rows = self._execute_sql_isolated(fixed_sql)
                                elapsed = int((time.time() - t1) * 1000)
                                logger.info(f"SQL retry succeeded for \"{kpi_name}\" in {elapsed}ms")

                                if rows and len(rows[0]) > 0:
                                    raw_val = rows[0][-1] if len(rows[0]) > 1 else rows[0][0]
                                    value = raw_val if raw_val is not None else 0
                                calculation_method = "sql_database_execution"
                                first_error = None  # Clear error on success

                            except Exception as retry_err:
                                elapsed = int((time.time() - t1) * 1000)
                                logger.error(f"SQL retry failed for \"{kpi_name}\" in {elapsed}ms: {retry_err}")

                        if first_error is not None:
                            calculation_method = "failed_sql_fallback_pandas"

                # PRIORITY 2: Pandas Formula Engine (Fallback)
                if calculation_method != "sql_database_execution" and formula:
                    try:
                        value = self.formula_engine.evaluate_formula(formula, df)
                        calculation_method = "pandas_formula_engine"
                    except Exception as pd_err:
                        logger.error(f"Formula evaluation failed for \"{kpi_name}\": {pd_err}")
                        value = 0

                # Standardize Result
                if hasattr(value, 'item'): value = value.item()
                if isinstance(value, (pd.Series, np.ndarray)) and value.size == 1: value = value[0]

                try:
                    value = float(value)
                except (ValueError, TypeError):
                    value = 0.0

                enhanced_kpi = {
                    **kpi,
                    "calculated_value": value,
                    "calculation_method": calculation_method,
                    "value_formatted": self._format_kpi_value(
                        value,
                        kpi.get("visualization_type", "number"),
                        unit=kpi.get("unit"),
                        name=kpi_name
                    )
                }

                logger.info(f"Calculated \"{kpi_name}\" = {value} ({calculation_method})")
                calculated_kpis.append(enhanced_kpi)

            except Exception as e:
                logger.error(f"Error processing KPI \"{kpi_name}\": {e}")
                calculated_kpis.append({**kpi, "calculated_value": 0, "error": str(e)})

        return calculated_kpis

    async def _plan_kpis_from_query(self, user_requirements: str, columns: List[str], domain: str) -> List[str]:
        """
        Helper: Asks the LLM to simply LIST the best KPIs based on the library standards.
        """
        try:
            from ..prompts import KPI_PLANNING_PROMPT, KPI_LIBRARY_CONTEXT
            
            prompt = KPI_PLANNING_PROMPT.format(
                user_requirements=user_requirements,
                columns=str(columns[:50]), 
                domain=domain,
                kpi_library=KPI_LIBRARY_CONTEXT
            )
            
            response = ai_service.generate_response(prompt, "kpi_planning")
            plan = ai_service.extract_json_from_output(response)
            
            logger.info(f"LLM output for kpi_planning: {json.dumps(plan, default=str)[:2000]}")
            
            if isinstance(plan, list):
                return plan
            return []
        except Exception as e:
            logger.warning(f"KPI Planning failed: {e}")
            return []

    def _categorize_metrics(self, calculated_kpis: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        categories = {}
        for kpi in calculated_kpis:
            raw_cat = kpi.get("category", "uncategorized")
            clean_cat = raw_cat.lower().replace(" ", "_")
            if clean_cat not in categories:
                categories[clean_cat] = []
            categories[clean_cat].append(kpi.get("name"))
        return categories

    # Regex to detect percentage-like KPI names when unit is not explicitly set
    _PERCENT_NAME_RE = re.compile(
        r'(percent|pct|ratio|rate|share|proportion|margin|growth|churn|conversion|coverage|utilization|efficiency)',
        re.IGNORECASE
    )
    _CURRENCY_NAME_RE = re.compile(
        r'(revenue|sales|cost|price|amount|total_amount|balance|payment|invoice|profit|spend|fee|income|expense|salary|wage|budget|ar\b|receivable)',
        re.IGNORECASE
    )

    def _format_kpi_value(self, value, format_type: str, unit: str = None, name: str = None) -> str:
        """Format a KPI value with smart rules:
        - Currency defaults to AED, no decimals if abs(value) >= 100
        - Percentages shown as "15%" with no decimals if abs >= 100, else 1 decimal
        - Plain numbers: no decimals if abs >= 100, else up to 2 decimals
        - Auto-detects percentage/currency from KPI name when unit is not set
        """
        if value is None:
            return "N/A"
        try:
            val = float(value)
        except (ValueError, TypeError):
            return str(value)

        # Determine the effective type from format_type and unit
        eff_type = (format_type or "").lower()
        eff_unit = (unit or "").lower()

        is_currency = eff_type in ("currency",) or eff_unit in ("currency", "aed", "$", "usd", "eur")
        is_percent = eff_type in ("percentage", "percent") or eff_unit in ("percentage", "percent", "%")

        # Auto-detect from KPI name only when unit is not explicitly set
        if not is_currency and not is_percent and not eff_unit and name:
            if self._PERCENT_NAME_RE.search(name):
                is_percent = True
            elif self._CURRENCY_NAME_RE.search(name):
                is_currency = True

        abs_val = abs(val)

        if is_percent:
            if abs_val >= 100:
                return f"{val:,.0f}%"
            return f"{val:,.1f}%"

        if is_currency:
            if abs_val >= 100:
                return f"{val:,.0f} AED"
            return f"{val:,.2f} AED"

        # Default number formatting
        if abs_val >= 100:
            return f"{val:,.0f}"
        if abs_val == 0:
            return "0"
        return f"{val:,.2f}"

    def _analyze_metric_correlations(self, df: pd.DataFrame, calculated_kpis: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # ... (Existing logic) ...
        correlations = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if len(numeric_cols) >= 2:
            try:
                corr_matrix = df[numeric_cols].corr()
                strong_corrs = []
                for i in range(len(numeric_cols)):
                    for j in range(i+1, len(numeric_cols)):
                        corr_value = corr_matrix.iloc[i, j]
                        if abs(corr_value) > 0.7:
                            strong_corrs.append({
                                "metric_a": numeric_cols[i],
                                "metric_b": numeric_cols[j],
                                "correlation": float(corr_value),
                                "strength": "strong" if abs(corr_value) > 0.8 else "moderate",
                                "direction": "positive" if corr_value > 0 else "negative"
                            })
                correlations = sorted(strong_corrs, key=lambda x: abs(x["correlation"]), reverse=True)[:10]
            except Exception as e:
                logger.debug(f"Correlation analysis failed: {e}")
        return correlations

    def _generate_basic_kpis_fallback(self, df: pd.DataFrame, domain: str) -> List[Dict[str, Any]]:
        kpis = []
        numeric_cols = [c for c in df.select_dtypes(include=[np.number]).columns 
                        if not (c.lower().endswith(('_id', 'id', '_key', 'code')))]
        
        kpis.append({
            "name": "Total Records",
            "description": "Total number of data records",
            "formula": "COUNT(*)",
            "category": "volume",
            "priority": "high",
            "visualization_type": "big_number"
        })
    
        for col in numeric_cols[:3]:
            kpis.extend([
                {
                    "name": f"Total {col}",
                    "description": f"Sum of all {col} values",
                    "formula": f"SUM({col})",
                    "category": "sum",
                    "priority": "medium",
                    "visualization_type": "big_number"
                },
                {
                    "name": f"Average {col}",
                    "description": f"Average value of {col}",
                    "formula": f"AVG({col})",
                    "category": "average",
                    "priority": "medium",
                    "visualization_type": "big_number"
                }
            ])
        return kpis

    def _get_fallback_metrics(self, df: pd.DataFrame) -> Dict[str, Any]:
        basic_kpis = self._generate_basic_kpis_fallback(df, "general")
        return {
            "kpis": basic_kpis,
            "metric_categories": self._categorize_metrics(basic_kpis),
            "metric_correlations": [],
            "key_drivers": [],
            "performance_scores": {"overall_score": 0},
            "metric_insights": [],
            "metric_summary": {
                "total_kpis": len(basic_kpis),
                "high_priority_kpis": 1,
                "calculated_at": datetime.utcnow().isoformat()
            }
        }