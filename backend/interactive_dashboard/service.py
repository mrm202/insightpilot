import json
import re
import time
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Union
from datetime import datetime

from sqlalchemy import text, inspect
from sqlalchemy.orm import Session


from .db_utils import set_statement_timeout
from .models import Dashboard, DashboardComponent, KPI, AlertRule, DashboardCreationTask, DashboardTaskStatus, DashboardRecommendation
from .schemas import DashboardCreate, DashboardUpdate
from .services.data_schema_service import DataSchemaUnderstandingService
from .services.metrics_service import MetricsService
from .services.visualization_service import VisualizationService
from .services.dashboard_management_service import DashboardManagementService
from .services.dashboard_layout_service import DashboardLayoutService

from utils.watsonx import ai_service
from utils.json_utils import json_extractor
from utils.logger import logger
from utils.dataframe_utils import dataframe_utils
from .prompts import QUERY_CONSTRAINTS_PROMPT, GLOBAL_DASHBOARD_DISCOVERY_PROMPT, REGENERATE_DASHBOARD_DISCOVERY_PROMPT, CHART_EDIT_PROMPT, DASHBOARD_CHAT_EDIT_PROMPT

class DashboardService:
    def __init__(self, db: Session):
        self.db = db
        self.schema_service = DataSchemaUnderstandingService()
        self.metrics_service = MetricsService(self.db)
        self.visualization_service = VisualizationService(self.db)
        self.management_service = DashboardManagementService(self.db)
        self.layout_service = DashboardLayoutService()
        self.dataframe_utils = dataframe_utils
        self._dashboard_cache = {}
    
    def _get_user_id(self, user: Any) -> str:
        """Extract user ID via management service"""
        return self.management_service._get_user_id(user)
            
    async def analyze_query_constraints(self, user_requirements: str, table_names: List[str]) -> Dict[str, str]:
        """
        Analyze user query to generate SQL WHERE clauses.
        """
        if not user_requirements:
            return {}
        
        try:
            constraints = {}
            inspector = inspect(self.db.bind)

            for table in table_names:
                # 1. Fetch Actual Schema with Types
                try:
                    columns = inspector.get_columns(table)
                    # Format: "column_name (type)"
                    schema_info = ", ".join([f"{col['name']} ({col['type']})" for col in columns])
                except Exception as e:
                    logger.warning(f"Could not fetch schema for table {table}: {e}")
                    schema_info = "Schema unavailable."

                # 2. Use Prompt
                prompt = QUERY_CONSTRAINTS_PROMPT.format(
                    user_requirements=user_requirements,
                    table=table,
                    schema_info=schema_info
                )
                
                response = ai_service.generate_response(prompt, "query_constraints")
                result = ai_service.extract_json_from_output(response)
                logger.info(f"LLM output for query_constraints ({table}): {json.dumps(result, default=str)}")

                if result and "where_clause" in result:
                    clause = result["where_clause"]
                    # Basic SQL Injection safeguard
                    if clause != "TRUE" and not any(x in clause.upper() for x in [";", "DROP", "DELETE", "TRUNCATE"]):
                        constraints[table] = clause
                        
            return constraints
        except Exception as e:
            logger.error(f"Constraint analysis failed: {e}")
            return {}
        
    async def _perform_enhanced_comprehensive_analysis(
        self, 
        df: pd.DataFrame, 
        user_requirements: Optional[str] = None,
        analysis_depth: str = "comprehensive",
        analysis_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform enhanced comprehensive analysis.
        Delegates all heavy lifting to specialized services.
        """
        try:
            logger.info(f"Input Data Shape: {df.shape}")

            # 1. Schema Analysis
            schema_result = await self.schema_service.analyze_data_schema(df)
            logger.debug(f"Schema analysis complete: {json_extractor.make_data_serializable(schema_result.get('schema', {}))}")
            
            # --- NEW: Generate Data Statistics Profile for AI Context ---
            # This fulfills the request to input data.summary in JSON format to prompts
            try:
                raw_stats = self.dataframe_utils.get_dataset_statistics(df)
                data_profile = json_extractor.make_data_serializable(raw_stats)
            except Exception as e:
                logger.warning(f"Failed to generate data profile: {e}")
                data_profile = {}

            # Extract table names and constraints
            table_names = None
            current_constraint = None
            primary_table_name = "dataset" # Default fallback

            if analysis_context:
                if "data_filters" in analysis_context:
                     # Check if specific table name is passed in filters (Standard for DB dashboards)
                     if "table_name" in analysis_context["data_filters"]:
                        single_table = analysis_context["data_filters"]["table_name"]
                        table_names = [single_table]
                        primary_table_name = single_table
                
                # Get the constraint specifically for this table iteration
                current_constraint = analysis_context.get("current_table_constraint")
            
            logger.info(f"Analysis Context - Table: {primary_table_name}, Constraints: {current_constraint is not None}")

            # 2. Metrics Analysis (Metrics Service)
            # UPDATED: Passing data_profile
            metrics_analysis = await self.metrics_service.perform_advanced_metrics_analysis(
                df, 
                schema_result, 
                user_requirements, 
                table_names, 
                current_constraint,
                data_profile=data_profile 
            )
            
            kpi_count = len(metrics_analysis.get("kpis", []))
            kpi_names = [k['name'] for k in metrics_analysis.get("kpis", [])[:3]]
            logger.info(f"Metrics analysis generated {kpi_count} KPIs, top 3: {kpi_names}")
            
            # 3. Visualization
            # Explicitly pass table_name to ensure SQL uses correct table
            # UPDATED: Passing data_profile
            visualization_analysis = await self.visualization_service.perform_advanced_visualization_analysis(
                df, 
                schema_result, 
                user_requirements, 
                constraints=current_constraint,
                metrics_context=metrics_analysis,
                table_name=primary_table_name,
                data_profile=data_profile
            )
            
            viz_count = len(visualization_analysis.get("chart_recommendations", []))
            logger.info(f"Visualization analysis recommended {viz_count} charts")
            
            # 4. Deep Analysis (Metrics Service)
            deep_analysis = await self.metrics_service.perform_holistic_analysis(
                df, schema_result, metrics_analysis
            )
            
            insight_count = len(deep_analysis.get("strategic_business_insights", {}).get("key_insights", []))
            logger.info(f"Deep analysis generated {insight_count} strategic insights")
            
            return {
                "dashboard_metadata": {
                    "name": "Enhanced AI Data Analysis Dashboard",
                    "generated_at": datetime.utcnow().isoformat(),
                    "data_shape": df.shape,
                    "total_records": len(df),
                    "user_requirements": user_requirements,
                    "analysis_depth": analysis_depth,
                    "analysis_version": "2.0"
                },
                "schema_analysis": schema_result,
                "enhanced_metrics": metrics_analysis,
                "advanced_visualizations": visualization_analysis,
                
                # Flatten the deep analysis results into the main response
                **deep_analysis,
                "columns_info": {
                    "names": list(df.columns),
                    "types": dict(df.dtypes.astype(str)),
                    "sample_data": json_extractor.make_data_serializable(df.head(5).to_dict('records')),
                }
            }
        except Exception as e:
            logger.error(f"Enhanced comprehensive analysis failed: {e}", exc_info=True)
            return self.metrics_service.get_basic_analysis_fallback(df)

    # --- Core Dashboard Creation Helper Methods ---
    def _prepare_dashboard_metadata(
        self, 
        name: str, 
        description: str, 
        source_description: str,
        data_filters: Dict[str, Any],
        user_id: str,
        analysis_result: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Prepare standardized dashboard metadata"""
        return {
            "name": name,
            "description": description or f"AI-generated dashboard from {source_description}",
            "layout_config": {},
            "data_filters": {
                **data_filters,
                "generated_at": datetime.utcnow().isoformat(),
                "source": source_description
            },
            "analysis_results": analysis_result or {},
            "created_by": user_id
        }

    async def _create_dashboard_from_dataframe(
        self,
        df: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
        user_id: str,
        dashboard_name: str,
        source_description: str,
        analysis_context: Optional[Dict[str, Any]] = None,
        layout_strategy: str = "intelligent",
        dashboard_type: str = "standard"
    ) -> Dict[str, Any]:
        """
        Core method to create dashboard.
        Handles passing constraints from context to analysis logic.
        """
        analysis_context = analysis_context or {}
        user_requirements = analysis_context.get("user_requirements")
        sql_constraints = analysis_context.get("data_filters", {}).get("sql_constraints") or {}
        
        aggregated_analysis = {
            "enhanced_metrics": {"kpis": []},
            "advanced_visualizations": {"chart_recommendations": [], "visualization_configurations": []},
            "strategic_business_insights": {"key_insights": []}
        }
        
        # --- Multi-Table Logic ---
        if isinstance(df, dict):
            if not df:
                return {"error": "No data available for analysis"}
            
            for table_name, table_df in df.items():
                if table_df.empty: 
                    continue
                
                cleaned_df = self.dataframe_utils.clean_dataframe(table_df)
                
                # Analyze specific table
                specific_reqs = f"{user_requirements or ''}. Focus on table: {table_name}"
                
                # Pass table name and SPECIFIC CONSTRAINT in context
                current_context = analysis_context.copy()
                if "data_filters" not in current_context: current_context["data_filters"] = {}
                current_context["data_filters"]["table_name"] = table_name
                
                # Extract specific constraint for this table to pass to metrics service
                table_constraint = sql_constraints.get(table_name)
                current_context["current_table_constraint"] = table_constraint

                table_analysis = await self._perform_enhanced_comprehensive_analysis(
                    cleaned_df, 
                    user_requirements=specific_reqs,
                    analysis_depth=analysis_context.get("analysis_depth", "comprehensive"),
                    analysis_context=current_context
                )
                
                # Log aggregation progress
                new_kpis = len(table_analysis.get("enhanced_metrics", {}).get("kpis", []))
                new_viz = len(table_analysis.get("advanced_visualizations", {}).get("chart_recommendations", []))
                logger.info(f"Table '{table_name}' Result: {new_kpis} KPIs, {new_viz} Visualizations found.")
                
                # Aggregate KPIs (with deduplication by SQL query AND name)
                kpis = table_analysis.get("enhanced_metrics", {}).get("kpis", [])
                seen_kpi_sqls = {
                    re.sub(r'\s+', ' ', k.get("sql_query", "").strip().upper())
                    for k in aggregated_analysis["enhanced_metrics"]["kpis"]
                    if k.get("sql_query")
                }
                seen_kpi_names = {
                    k.get("name", "").strip().lower()
                    for k in aggregated_analysis["enhanced_metrics"]["kpis"]
                }
                for kpi in kpis:
                    # Detect actual tables referenced in the SQL query
                    sql = kpi.get("sql_query", "")
                    if sql:
                        # Deduplicate: skip KPIs with identical SQL across tables
                        normalized_sql = re.sub(r'\s+', ' ', sql.strip().upper())
                        if normalized_sql in seen_kpi_sqls:
                            logger.info(f"Skipping duplicate KPI '{kpi.get('name')}' (same SQL already aggregated)")
                            continue
                        seen_kpi_sqls.add(normalized_sql)

                        sql_tables = set(re.findall(r'(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)', sql, re.IGNORECASE))
                        sql_tables -= {"SELECT", "WHERE", "GROUP", "ORDER", "LIMIT", "WITH", "AS"}
                        if sql_tables and table_name not in sql_tables:
                            kpi["source_table"] = ", ".join(sorted(sql_tables))
                        else:
                            kpi["source_table"] = table_name
                    else:
                        kpi["source_table"] = table_name

                    if table_name.lower() not in kpi["name"].lower():
                         kpi["name"] = f"{kpi['name']} ({kpi['source_table']})"

                    # Secondary dedup: skip KPIs with identical final name
                    final_name = kpi["name"].strip().lower()
                    if final_name in seen_kpi_names:
                        logger.info(f"Skipping duplicate KPI '{kpi['name']}' (same name already exists)")
                        continue
                    seen_kpi_names.add(final_name)

                    aggregated_analysis["enhanced_metrics"]["kpis"].append(kpi)
                
                # Aggregate Visualizations
                viz_recs = table_analysis.get("advanced_visualizations", {}).get("chart_recommendations", [])
                viz_configs = table_analysis.get("advanced_visualizations", {}).get("visualization_configurations", [])

                # Prefix chart_ids with table name to prevent cross-table collisions
                # in the layout service's config_map lookup
                for rec in viz_recs:
                    original_id = rec.get("chart_id", "")
                    rec["chart_id"] = f"{table_name}_{original_id}"
                for cfg in viz_configs:
                    original_id = cfg.get("chart_id", "")
                    cfg["chart_id"] = f"{table_name}_{original_id}"

                aggregated_analysis["advanced_visualizations"]["chart_recommendations"].extend(viz_recs)
                aggregated_analysis["advanced_visualizations"]["visualization_configurations"].extend(viz_configs)
            
                # Aggregate Insights
                insights = table_analysis.get("strategic_business_insights", {}).get("key_insights", [])
                aggregated_analysis["strategic_business_insights"]["key_insights"].extend(insights)

            if not aggregated_analysis["enhanced_metrics"]["kpis"]:
                return {"error": "Analysis yielded no results from provided tables."}

            aggregated_analysis["enhanced_metrics"]["kpis"] = aggregated_analysis["enhanced_metrics"]["kpis"][:8]
            analysis_result = aggregated_analysis
            
        # --- Single DataFrame Logic ---
        else:
            if df.empty:
                return {"error": "No data available for analysis"}

            cleaned_df = self.dataframe_utils.clean_dataframe(df)
            analysis_result = await self._perform_enhanced_comprehensive_analysis(
                cleaned_df, 
                user_requirements=user_requirements,
                analysis_depth=analysis_context.get("analysis_depth", "comprehensive"),
                analysis_context=analysis_context
            )

        layout_config = await self.layout_service.generate_layout(
            analysis_result, 
            user_id, 
            strategy=layout_strategy,
            dashboard_type=dashboard_type
        )
        
        comp_count = len(layout_config.get("components", []))

        # Prepare Dashboard Metadata
        dashboard_data = self._prepare_dashboard_metadata(
            name=dashboard_name,
            description=f"AI-generated dashboard from {source_description}. {user_requirements or ''}",
            source_description=source_description,
            data_filters=analysis_context.get("data_filters", {}),
            user_id=user_id,
            analysis_result=analysis_result
        )
        dashboard_data["layout_config"] = layout_config

        dashboard = self.management_service.create_dashboard_record(dashboard_data)

        components_list = layout_config.get("components", [])
        try:
            created_components = []
            for comp_data in components_list:
                safe_data_source = json_extractor.make_data_serializable(comp_data.get("data_source", {}))
                safe_config = json_extractor.make_data_serializable(comp_data.get("config", {}))
                safe_position = json_extractor.make_data_serializable(comp_data.get("position", {}))

                component = DashboardComponent(
                    dashboard_id=dashboard.id,
                    component_type=comp_data.get("component_type", "chart"),
                    title=comp_data.get("title", "Untitled"),
                    data_source=safe_data_source,
                    visualization_config=safe_config,
                    position=safe_position,
                    created_by=user_id,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                self.db.add(component)
                created_components.append(component)
            self.db.commit()

            # Backfill real DB IDs into layout_config so the frontend
            # can reference components by their actual database IDs
            for i, component in enumerate(created_components):
                self.db.refresh(component)
                if i < len(components_list):
                    components_list[i]["component_id"] = component.id
            dashboard.layout_config = json_extractor.make_data_serializable(layout_config)
            self.db.commit()

            logger.info(f"Saved Dashboard (ID: {dashboard.id}) and {len(components_list)} components to DB.")
        except Exception as e:
            logger.error(f"Failed to save dashboard components: {e}")
            self.db.rollback()
        
        await self._store_kpis_and_alerts(dashboard.id, analysis_result, user_id)

        return {
            "dashboard_id": dashboard.id,
            "dashboard_name": dashboard.name,
            "analysis_results": json_extractor.make_data_serializable(analysis_result),
            "layout_config": json_extractor.make_data_serializable(layout_config),
            "created_at": dashboard.created_at.isoformat(),
            "dashboard_type": dashboard_type,
            "component_count": len(components_list),
            "message": "Dashboard created successfully"
        }

    # --- Public Dashboard Creation Methods ---
    async def create_generated_dashboard(
        self, 
        user: Any, 
        df: Union[pd.DataFrame, Dict[str, pd.DataFrame]], 
        dashboard_name: str, 
        source_description: str,
        user_requirements: Optional[str] = None,
        dashboard_type: str = "standard",
        constraints: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Centralized method to create a dashboard from DataFrames.
        Now accepts 'constraints' to pass SQL context down to KPI generation.
        """
        user_id = self._get_user_id(user)
        
        analysis_context = {
            "user_requirements": user_requirements,
            "data_filters": {
                "custom_requirements": user_requirements,
                "dashboard_type": dashboard_type,
                "sql_constraints": constraints # Store constraints for downstream services
            }
        }
        
        return await self._create_dashboard_from_dataframe(
            df=df,
            user_id=user_id,
            dashboard_name=dashboard_name,
            source_description=source_description,
            analysis_context=analysis_context,
            layout_strategy="intelligent",
            dashboard_type=dashboard_type
        )
    
    async def create_database_table_dashboard(
        self, 
        user: Any, 
        table_name: str, 
        dashboard_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create enhanced dashboard from database table"""
        user_id = self._get_user_id(user)
        logger.info(f"Creating database table dashboard for user: {user_id}, table: {table_name}")
        
        df = await self._get_dataframe_from_table(table_name)
        if df.empty:
            return {"error": f"No data available in table: {table_name}"}
        
        analysis_context = {
            "data_filters": {
                "table_name": table_name,
                "source": "database_table",
                "row_count": len(df),
                "column_count": len(df.columns)
            }
        }
        
        return await self._create_dashboard_from_dataframe(
            df=df,
            user_id=user_id,
            dashboard_name=dashboard_name or f"Table Analysis - {table_name}",
            source_description=f"Database table: {table_name}",
            analysis_context=analysis_context
        )

    async def get_dashboard_data_with_visualizations(
        self, 
        dashboard_id: int, 
        user: Any
    ) -> Dict[str, Any]:
        """Retrieves dashboard components and generates visualizations"""
        user_id = self._get_user_id(user)
        
        # Try cache first
        cache_key = f"{dashboard_id}_{user_id}"
        if cache_key in self._dashboard_cache:
            cached_data = self._dashboard_cache[cache_key]
            if (datetime.utcnow() - cached_data["cached_at"]).seconds < 300:  # 5 minute cache
                return cached_data["data"]
        
        # Delegate DB Fetch to Management Service
        dashboard = self.management_service.get_dashboard_by_id(dashboard_id, user_id)
        
        if not dashboard:
            raise ValueError(f"Dashboard {dashboard_id} not found for user {user_id}")

        # Delegate Component Fetch to Management Service
        components = self.management_service.get_dashboard_components(dashboard_id, user_id)
        
        visualizations = []
        
        for comp in components:
            try:
                comp_data = await self._process_dashboard_component(comp)
                visualizations.append(comp_data)
            except Exception as e:
                logger.error(f"Visualization failed for {comp.title}: {e}")
                visualizations.append(self._create_error_component(comp, e))
        
        result = {
            "dashboard": {
                "id": dashboard.id, 
                "name": dashboard.name,
                "layout_config": dashboard.layout_config or {},
                "description": dashboard.description
            }, 
            "components": visualizations
        }
        
        # Cache the result
        self._dashboard_cache[cache_key] = {
            "data": result,
            "cached_at": datetime.utcnow()
        }
        
        return result
    
    async def refresh_dashboard_data(self, dashboard_id: int, user: Any) -> Dict[str, Any]:
        """
        Re-execute stored SQL for all components and update their values.
        KPI components: re-run scalar SQL, update calculated_value and value_formatted.
        Chart components: re-fetch data via SQL, regenerate Plotly visualization.
        Uses engine.connect() (not self.db.execute()) per project conventions.
        """
        user_id = self._get_user_id(user)
        dashboard = self.management_service.get_dashboard_by_id(dashboard_id, user_id)
        if not dashboard:
            raise ValueError(f"Dashboard {dashboard_id} not found for user {user_id}")

        components = self.management_service.get_dashboard_components(dashboard_id, user_id)
        if not components:
            raise ValueError(f"No components found for dashboard {dashboard_id}")

        refreshed = []
        engine = self.db.get_bind()

        for comp in components:
            data_source = dict(comp.data_source or {})
            sql_query = data_source.get("sql") or data_source.get("query")

            if not sql_query:
                refreshed.append({
                    "id": comp.id,
                    "title": comp.title,
                    "status": "skipped",
                    "reason": "no_sql"
                })
                continue

            try:
                if comp.component_type == "advanced_kpi":
                    # KPI: execute scalar SQL, update value
                    logger.info(f"Executing KPI refresh SQL for component {comp.id}: {sql_query}")
                    with engine.connect() as conn:
                        set_statement_timeout(conn)
                        result = conn.execute(text(sql_query))
                        rows = result.fetchall()

                    value = 0
                    if rows and len(rows[0]) > 0:
                        raw_val = rows[0][0]
                        value = raw_val if raw_val is not None else 0

                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        value = 0.0

                    # Skip zero-value KPIs - they don't convey useful information
                    if value == 0.0:
                        refreshed.append({
                            "id": comp.id,
                            "title": comp.title,
                            "status": "skipped",
                            "reason": "zero_value"
                        })
                        continue

                    # Format the value
                    kpi_data = data_source.get("kpi_data", {})
                    value_formatted = self.metrics_service._format_kpi_value(
                        value,
                        kpi_data.get("visualization_type", "number"),
                        unit=kpi_data.get("unit"),
                        name=comp.title
                    )

                    # Update kpi_data in data_source
                    kpi_data["calculated_value"] = value
                    kpi_data["value_formatted"] = value_formatted
                    data_source["kpi_data"] = kpi_data
                    comp.data_source = data_source
                    comp.updated_at = datetime.utcnow()

                    refreshed.append({
                        "id": comp.id,
                        "title": comp.title,
                        "status": "refreshed",
                        "component_type": "advanced_kpi",
                        "new_value": value,
                        "value_formatted": value_formatted
                    })

                else:
                    # Chart: re-fetch DataFrame, regenerate visualization
                    df = self._fetch_dataframe_for_component(comp, data_source)

                    if df is not None and not df.empty:
                        config = comp.visualization_config or {}
                        viz_data = self.visualization_service.create_visualization(
                            df, comp.component_type, {**config, "title": comp.title}
                        )

                        if viz_data and viz_data.get("chart_type") != "error":
                            # Update the plotly_config in data_source
                            # create_visualization returns chart_data, not plotly_config
                            chart_data = json_extractor.make_data_serializable(
                                viz_data.get("chart_data", {})
                            )
                            data_source["plotly_config"] = chart_data
                            comp.data_source = data_source
                            comp.visualization_config = json_extractor.make_data_serializable(config)
                            comp.updated_at = datetime.utcnow()

                            refreshed.append({
                                "id": comp.id,
                                "title": comp.title,
                                "status": "refreshed",
                                "component_type": comp.component_type
                            })
                        else:
                            refreshed.append({
                                "id": comp.id,
                                "title": comp.title,
                                "status": "error",
                                "reason": "visualization_generation_failed"
                            })
                    else:
                        refreshed.append({
                            "id": comp.id,
                            "title": comp.title,
                            "status": "error",
                            "reason": "no_data_returned"
                        })

            except Exception as e:
                logger.error(f"Refresh failed for component {comp.id} ({comp.title}): {e}")
                refreshed.append({
                    "id": comp.id,
                    "title": comp.title,
                    "status": "error",
                    "reason": str(e)
                })

        # Update dashboard timestamp
        dashboard.last_refreshed_at = datetime.utcnow()
        self.db.commit()

        # Invalidate cache
        self._invalidate_dashboard_cache(dashboard_id, user_id)

        logger.info(f"Dashboard {dashboard_id} refreshed: {len(refreshed)} components processed")

        return {
            "dashboard_id": dashboard_id,
            "last_refreshed_at": dashboard.last_refreshed_at.isoformat(),
            "components_refreshed": len([r for r in refreshed if r["status"] == "refreshed"]),
            "components_skipped": len([r for r in refreshed if r["status"] == "skipped"]),
            "components_failed": len([r for r in refreshed if r["status"] == "error"]),
            "details": refreshed
        }

    async def _process_dashboard_component(self, component: DashboardComponent) -> Dict[str, Any]:
        """Process a single dashboard component by fetching its specific data"""
        data_source = component.data_source or {}

        # KPI components: extract scalar value directly via SQL, skip Plotly chart creation
        if component.component_type == "advanced_kpi":
            return self._process_kpi_component(component, data_source)

        # Chart components: fetch DataFrame and create Plotly visualization
        df = self._fetch_dataframe_for_component(component, data_source)

        if df is None or df.empty:
            return {
                "title": component.title,
                "type": component.component_type,
                "visualization_data": {
                    "chart_type": "error",
                    "chart_data": {"error": "No data available for this component"},
                    "title": component.title
                },
                "position": component.position or {}
            }

        # Ensure visualization service uses the specific df
        config = component.visualization_config or {}
        visualization_data = self.visualization_service.create_visualization(
            df,
            component.component_type,
            {**config, "title": component.title}
        )

        return {
            "title": component.title,
            "type": component.component_type,
            "visualization_data": visualization_data,
            "position": component.position or {}
        }

    def _process_kpi_component(self, component: DashboardComponent, data_source: Dict[str, Any]) -> Dict[str, Any]:
        """Process a KPI component by re-executing its SQL and returning the scalar value."""
        kpi_data = data_source.get("kpi_data", {})
        sql_query = data_source.get("sql") or data_source.get("query")

        # Start with stored value as fallback
        value = kpi_data.get("calculated_value", 0)
        value_formatted = kpi_data.get("value_formatted", str(value))

        # Re-execute SQL for a fresh value
        if sql_query:
            try:
                engine = self.db.get_bind()
                with engine.connect() as conn:
                    set_statement_timeout(conn)
                    result = conn.execute(text(sql_query))
                    rows = result.fetchall()

                if rows and len(rows[0]) > 0:
                    raw_val = rows[0][-1] if len(rows[0]) > 1 else rows[0][0]
                    if raw_val is not None:
                        value = float(raw_val)
                        value_formatted = self.metrics_service._format_kpi_value(
                            value,
                            kpi_data.get("visualization_type", "number"),
                            unit=kpi_data.get("unit"),
                            name=component.title
                        )
            except Exception as e:
                logger.warning(f"KPI SQL re-execution failed for {component.title}, using stored value: {e}")

        return {
            "title": component.title,
            "type": "advanced_kpi",
            "data": {
                "value": value,
                "value_formatted": value_formatted,
                "category": kpi_data.get("category"),
                "description": kpi_data.get("description"),
                "unit": kpi_data.get("unit"),
                "source_table": kpi_data.get("source_table"),
                "sql_query": sql_query,
            },
            "visualization_config": component.visualization_config or {},
            "position": component.position or {}
        }
    
    def _fetch_dataframe_for_component(self, component: DashboardComponent, data_source: Dict[str, Any]) -> Optional[pd.DataFrame]:
        """Execute the component's SQL query using an isolated connection with statement timeout"""
        sql_query = data_source.get("sql") or data_source.get("query")
        # Backward compat: old creation-flow components store SQL in chart_config
        if not sql_query:
            chart_config = data_source.get("chart_config", {})
            if isinstance(chart_config, dict):
                sql_query = chart_config.get("sql_query")
        if not sql_query:
            logger.warning(f"Component {component.id} has no SQL query in data_source")
            return None

        try:
            logger.info(f"Executing SQL for component {component.id}: {sql_query}")
            engine = self.db.get_bind()
            with engine.connect() as conn:
                set_statement_timeout(conn)
                result = conn.execute(text(sql_query))
                columns = list(result.keys())
                rows = result.fetchall()

            logger.info(f"SQL returned {len(rows)} rows for component {component.id}")

            if not rows:
                return pd.DataFrame(columns=columns)

            df = pd.DataFrame(rows, columns=columns)
            return self.dataframe_utils.clean_dataframe(df)

        except Exception as e:
            logger.error(f"SQL execution failed for component {component.id}: {sql_query} | Error: {e}")
            return None

    def _create_error_component(self, component: DashboardComponent, error: Exception) -> Dict[str, Any]:
        """Create error component for failed visualizations"""
        return {
            "title": component.title,
            "type": component.component_type,
            "visualization_data": {
                "chart_type": "error",
                "chart_data": {"error": f"Visualization failed: {str(error)}"},
                "title": component.title,
                "config": {
                    "displayModeBar": True,
                    "displaylogo": False
                }
            },
            "position": component.position or {}
        }

    # --- Data Access Methods ---
    
    async def _get_dataframe_from_table(self, table_name: str) -> pd.DataFrame:
        """Get dataframe from database table using isolated connection with statement timeout."""
        logger.info(f"Fetching data for table '{table_name}'")
        try:
            # Validate table exists in DB via introspection
            clean_table = re.sub(r'[^a-zA-Z0-9_]', '', table_name)
            inspector = inspect(self.db.bind)
            if clean_table not in inspector.get_table_names():
                logger.error(f"Table '{clean_table}' does not exist in the database")
                return pd.DataFrame()

            query_text = f"SELECT * FROM {clean_table} LIMIT 50000"
            engine = self.db.get_bind()

            start_time = time.time()
            with engine.connect() as conn:
                set_statement_timeout(conn)
                result = conn.execute(text(query_text))
                columns = list(result.keys())
                data = result.fetchall()

            execution_time = time.time() - start_time
            logger.info(f"Query for '{clean_table}' executed in {execution_time:.3f}s")

            df = pd.DataFrame(data, columns=columns)
            df = self.dataframe_utils.clean_dataframe(df)

            logger.info(f"Loaded {len(df)} rows, {len(df.columns)} columns from '{clean_table}'")

            if len(df) == 0:
                logger.warning(f"Table '{clean_table}' returned 0 rows")

            return df

        except Exception as e:
            logger.error(f"Failed to load data from table '{table_name}': {e}")
            return pd.DataFrame()

    async def _store_kpis_and_alerts(
        self, 
        dashboard_id: int, 
        analysis_result: Dict[str, Any], 
        user_id: str
    ):
        """Store KPIs and alert rules from analysis"""
        try:
            metrics = analysis_result.get("enhanced_metrics", {}).get("kpis", [])
            
            for metric in metrics[:10]:
                try:
                    kpi = KPI(
                        name=metric.get("name", "Unnamed KPI"),
                        description=metric.get("description", ""),
                        formula=metric.get("formula", ""),
                        data_source={
                            "dashboard_id": dashboard_id,
                            "metric_type": metric.get("type", "calculated")
                        },
                        target_value=metric.get("target_value"),
                        unit=metric.get("unit", ""),
                        category=metric.get("category", "general"),
                        is_active=True,
                        created_by=user_id,
                        created_at=datetime.utcnow()
                    )
                    self.db.add(kpi)

                    thresholds = metric.get("thresholds")
                    if thresholds:
                        # Flush to get the KPI's auto-generated ID before referencing it
                        self.db.flush()
                        alert_rule = AlertRule(
                            name=f"Alert for {metric.get('name')}",
                            description=f"Monitor {metric.get('name')} for threshold breaches",
                            kpi_id=kpi.id,
                            condition={
                                "thresholds": thresholds,
                                "check_frequency": "daily",
                                "notification_channels": ["email", "dashboard"]
                            },
                            severity="medium",
                            is_active=True,
                            created_by=user_id,
                            created_at=datetime.utcnow()
                        )
                        self.db.add(alert_rule)
                        
                except Exception as e:
                    logger.warning(f"Failed to store KPI {metric.get('name')}: {e}")
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to store KPIs and alerts: {e}")
            self.db.rollback()

    # --- Dashboard Management Proxy Methods ---
    # These methods delegate to the ManagementService to maintain backward compatibility
    
    def get_dashboards(self, current_user: Any, skip: int = 0, limit: int = 20, search: Optional[str] = None) -> tuple[List[Dashboard], int]:
        return self.management_service.get_dashboards(current_user, skip, limit, search)

    def get_dashboard_by_id(self, dashboard_id: int, current_user: Any) -> Optional[Dashboard]:
        return self.management_service.get_dashboard_by_id(dashboard_id, current_user)
        
    def get_dashboard_components(self, dashboard_id: int, user: Any) -> Optional[List[DashboardComponent]]:
        return self.management_service.get_dashboard_components(dashboard_id, user)

    def create_dashboard(self, dashboard: DashboardCreate, current_user: Any) -> Dashboard:
        return self.management_service.create_dashboard(dashboard, current_user)

    def update_dashboard(self, dashboard_id: int, dashboard: DashboardUpdate, current_user: Any) -> Optional[Dashboard]:
        return self.management_service.update_dashboard(dashboard_id, dashboard, current_user)

    def delete_dashboard(self, dashboard_id: int, current_user: Any) -> bool:
        return self.management_service.delete_dashboard(dashboard_id, current_user)
    
    def get_user_dashboards(self, user: Any) -> List[Dashboard]:
        return self.management_service.get_user_dashboards(user)

    def get_dashboard_with_components(self, dashboard_id: int, user: Any) -> Optional[Dashboard]:
        return self.management_service.get_dashboard_with_components(dashboard_id, user)
    
    async def get_data_from_db_selection(
        self,
        selection: Optional[Dict[str, List[str]]] = None,
        table_names: Optional[List[str]] = None,
        limit: int = 50000,
        constraints: Optional[Dict[str, str]] = None
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetches data with support for SQL WHERE constraints.
        Uses isolated connections with statement timeout since constraints
        may include LLM-generated WHERE clauses.
        """
        try:
            frames = {}
            constraints = constraints or {}
            engine = self.db.get_bind()

            # Columns to drop from all fetched DataFrames
            drop_cols_all = {'_metadata', 'ingestion_log_id'}
            drop_cols_selection = drop_cols_all | {'created_at', 'updated_at'}

            # Logic for Specific Columns
            if selection:
                for table, columns in selection.items():
                    clean_table = re.sub(r'[^a-zA-Z0-9_]', '', table)

                    where_clause = constraints.get(table)
                    where_stmt = f"WHERE {where_clause}" if where_clause else ""

                    if not columns:
                        query = f"SELECT * FROM {clean_table} {where_stmt} LIMIT {limit}"
                    else:
                        clean_cols = [re.sub(r'[^a-zA-Z0-9_]', '', c) for c in columns]
                        query = f"SELECT {', '.join(clean_cols)} FROM {clean_table} {where_stmt} LIMIT {limit}"

                    try:
                        logger.info(f"Fetching selection from {table}: {query}")
                        with engine.connect() as conn:
                            set_statement_timeout(conn)
                            result = conn.execute(text(query))
                            df = pd.DataFrame(result.fetchall(), columns=result.keys())

                        df = self.dataframe_utils.clean_dataframe(df)

                        existing_drop = [c for c in drop_cols_selection if c in df.columns]
                        if existing_drop:
                            df = df.drop(columns=existing_drop)

                        if not df.empty:
                            frames[table] = df
                            logger.info(f"Fetched {len(df)} rows from {table}")

                    except Exception as e:
                        logger.warning(f"Could not fetch selection from {table}: {e}")

            # Logic for Whole Tables
            elif table_names:
                for table in table_names:
                    clean_table = re.sub(r'[^a-zA-Z0-9_]', '', table)

                    where_clause = constraints.get(table)
                    where_stmt = f"WHERE {where_clause}" if where_clause else ""

                    try:
                        query = f"SELECT * FROM {clean_table} {where_stmt} LIMIT {limit}"
                        logger.info(f"Fetching table {table}: {query}")

                        with engine.connect() as conn:
                            set_statement_timeout(conn)
                            result = conn.execute(text(query))
                            df = pd.DataFrame(result.fetchall(), columns=result.keys())

                        df = self.dataframe_utils.clean_dataframe(df)

                        # Fallback: if constraint returned no rows, retry without it
                        if df.empty and where_clause:
                            logger.warning(f"Constraint for '{table}' returned 0 rows, retrying without filter")
                            fallback_query = f"SELECT * FROM {clean_table} LIMIT {limit}"
                            with engine.connect() as conn:
                                set_statement_timeout(conn)
                                result = conn.execute(text(fallback_query))
                                df = pd.DataFrame(result.fetchall(), columns=result.keys())
                            df = self.dataframe_utils.clean_dataframe(df)

                        existing_drop = [c for c in drop_cols_all if c in df.columns]
                        if existing_drop:
                            df = df.drop(columns=existing_drop)

                        if not df.empty:
                            frames[table] = df
                            logger.info(f"Fetched {len(df)} rows from {table}")

                    except Exception as e:
                        logger.warning(f"Could not fetch table {table}: {e}")

            return frames

        except Exception as e:
            logger.error(f"Error fetching DB selection: {e}")
            return {}
        
    def get_cached_recommendations(self, user_id: int) -> List[Dict[str, Any]]:
        """Query DashboardRecommendation table for cached recommendations for this user."""
        try:
            rows = self.db.query(DashboardRecommendation).filter(
                DashboardRecommendation.user_id == user_id
            ).order_by(DashboardRecommendation.id).all()

            if not rows:
                return []

            return [
                {
                    "recommendation": row.recommendation,
                    "description": row.description,
                    "tables": row.tables or [],
                    "kpis": row.kpis or [],
                    "complexity": row.complexity,
                    "business_value": row.business_value,
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to fetch cached recommendations: {e}")
            return []

    def save_recommendations(self, user_id: int, recommendations: List[Dict[str, Any]]):
        """Append new recommendations for user (does not delete existing)."""
        try:
            for rec in recommendations:
                row = DashboardRecommendation(
                    user_id=user_id,
                    recommendation=rec.get("recommendation", ""),
                    description=rec.get("description"),
                    tables=rec.get("tables", []),
                    kpis=rec.get("kpis", []),
                    complexity=rec.get("complexity"),
                    business_value=rec.get("business_value"),
                    created_at=datetime.utcnow(),
                )
                self.db.add(row)

            self.db.commit()
            logger.info(f"Appended {len(recommendations)} recommendations for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to save recommendations: {e}")
            self.db.rollback()

    async def generate_system_dashboard_recommendations(
        self,
        user: Any,
        ignore_list: Optional[List[str]] = None,
        regenerate: bool = False,
        previous_recommendations: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Scans the entire database (filtering empty/ignored tables) and uses AI
        to suggest high-value dashboards based on table relationships.

        If regenerate=False: returns cached results from DB if they exist,
        otherwise generates via LLM and saves to DB.

        If regenerate=True: uses REGENERATE prompt with previous recommendations
        as context, saves new results to DB, and returns them.
        """
        user_id = self._get_user_id(user)

        # DB-first: return cached if not regenerating
        if not regenerate:
            cached = self.get_cached_recommendations(int(user_id))
            if cached:
                logger.info(f"Returning {len(cached)} cached recommendations for user {user_id}")
                return cached

        ignore_list = [t.lower() for t in (ignore_list or [])]

        # Default system tables to ignore
        SYSTEM_IGNORE = [
            "data_ingestion_logs",
            "data_sources",
            "data_transformations",
            "unified_financial_records",
            "ingestion_tasks",
            'schema_mappings_db', "users", "user_preferences",
            "dashboards", "dashboard_components", "kpis", "alert_rules", 'dashboard_creation_tasks',
            'dashboard_recommendations'
        ]
        ignore_list.extend(SYSTEM_IGNORE)

        valid_tables_summary = []

        try:
            # 1. Fetch all table names in the public schema
            inspector = inspect(self.db.bind)
            all_tables = inspector.get_table_names()

            for table in all_tables:
                if table.lower() in ignore_list:
                    continue

                try:
                    # 2. Check for Data Existence (Efficiently)
                    has_data_query = text(f"SELECT 1 FROM {table} LIMIT 1")
                    result = self.db.execute(has_data_query).fetchone()

                    if not result:
                        logger.debug(f"Skipping empty table: {table}")
                        continue

                    # 3. Get Lightweight Schema (Column Names Only)
                    columns = [col['name'] for col in inspector.get_columns(table)]

                    # Store summary for AI
                    valid_tables_summary.append(f"Table: {table} | Columns: {', '.join(columns)}")

                except Exception as e:
                    logger.warning(f"Could not inspect table {table}: {e}")
                    continue

            if not valid_tables_summary:
                return [{"recommendation": "No Data Available", "tables": [], "description": "No tables with data found."}]

            # 4. Generate AI Recommendations
            schema_context = "\n".join(valid_tables_summary)

            if regenerate and previous_recommendations:
                prev_text = "\n".join(
                    f"- {r.get('recommendation', '')}: {r.get('description', '')}"
                    for r in previous_recommendations
                )
                prompt = REGENERATE_DASHBOARD_DISCOVERY_PROMPT.format(
                    schema_summary=schema_context,
                    previous_recommendations=prev_text,
                )
            else:
                prompt = GLOBAL_DASHBOARD_DISCOVERY_PROMPT.format(
                    schema_summary=schema_context,
                    existing_titles=""
                )

            logger.info("Sending schema summary to AI for dashboard discovery...")
            response = ai_service.generate_response(prompt, "dashboard_discovery")
            recommendations = ai_service.extract_json_from_output(response)
            logger.info(f"LLM output for dashboard_discovery: {json.dumps(recommendations, default=str)[:2000]}")

            # 5. Validation & Cleanup
            final_recommendations = []
            if isinstance(recommendations, list):
                for rec in recommendations:
                    # Verify required tables actually exist in our valid list
                    # (Prevent AI hallucination of tables)
                    suggested_tables = rec.get("tables", [])
                    valid_suggested = [t for t in suggested_tables if any(f"Table: {t} " in s for s in valid_tables_summary)]

                    if valid_suggested:
                        rec["tables"] = valid_suggested
                        final_recommendations.append(rec)

            # 6. Deduplicate against existing recommendations
            if regenerate and previous_recommendations:
                existing_titles = {
                    r.get("recommendation", "").strip().lower()
                    for r in previous_recommendations
                }
                before_count = len(final_recommendations)
                final_recommendations = [
                    r for r in final_recommendations
                    if r.get("recommendation", "").strip().lower() not in existing_titles
                ]
                removed = before_count - len(final_recommendations)
                if removed:
                    logger.info(f"Removed {removed} duplicate recommendations matching existing titles")

            # 7. Save to DB (appends, does not replace)
            if final_recommendations:
                self.save_recommendations(int(user_id), final_recommendations)

            # When regenerating, return old + new combined
            if regenerate and previous_recommendations:
                return previous_recommendations + final_recommendations

            return final_recommendations

        except Exception as e:
            logger.error(f"Dashboard discovery failed: {e}", exc_info=True)
            return []

    # --- Component Edit Orchestration ---

    CONFIG_ONLY_FIELDS = {'title', 'colors', 'show_legend', 'show_data_labels', 'orientation'}
    STRUCTURAL_FIELDS = {'component_type', 'x_column', 'y_column', 'aggregation', 'sort_by', 'sort_order', 'limit', 'filter_sql'}

    def _classify_edit(self, edit_data: Dict[str, Any]) -> str:
        """Classify whether an edit is config-only or structural"""
        provided_keys = set(edit_data.keys())
        if provided_keys & self.STRUCTURAL_FIELDS:
            return "structural"
        return "config_only"

    def _rebuild_data_source(self, component: DashboardComponent, edit_data: Dict[str, Any]) -> Dict[str, Any]:
        """Rebuild the component's data_source SQL when axes/aggregation change"""
        data_source = dict(component.data_source or {})
        config = component.visualization_config or {}

        # Determine current and new values
        x_col = edit_data.get('x_column') or config.get('x_column') or config.get('x')
        y_col = edit_data.get('y_column') or config.get('y_column') or config.get('y')
        aggregation = edit_data.get('aggregation') or config.get('aggregation', 'sum')
        # "none" is not a valid SQL aggregate function — default to "sum"
        # (scatter charts store aggregation="none" but bar/line/etc need a real aggregate)
        if aggregation.lower() == "none":
            aggregation = "sum"
        sort_by = edit_data.get('sort_by') or config.get('sort_by')
        sort_order = edit_data.get('sort_order') or config.get('sort_order', 'desc')
        limit = edit_data.get('limit') or config.get('limit')
        filter_sql = edit_data.get('filter_sql') or data_source.get('filter_sql')

        # Get the table name from existing data_source
        table_name = data_source.get('table') or data_source.get('table_name')

        # Backward compat: extract table from existing SQL or chart_config
        if not table_name:
            existing_sql = data_source.get('sql') or data_source.get('query', '')
            if not existing_sql:
                chart_config = data_source.get('chart_config', {})
                if isinstance(chart_config, dict):
                    existing_sql = chart_config.get('sql_query', '')
            if existing_sql:
                match = re.search(r'\bFROM\s+([a-zA-Z0-9_]+)', existing_sql, re.IGNORECASE)
                if match:
                    table_name = match.group(1)

        # Backward compat: extract x/y from chart_config recommendation
        if not x_col or not y_col:
            chart_config = data_source.get('chart_config', {})
            if isinstance(chart_config, dict):
                if not x_col:
                    x_axis = chart_config.get('x_axis', {})
                    x_col = x_axis.get('column', '') if isinstance(x_axis, dict) else str(x_axis) if x_axis else ''
                if not y_col:
                    y_axis = chart_config.get('y_axis', {})
                    y_col = y_axis.get('column', '') if isinstance(y_axis, dict) else str(y_axis) if y_axis else ''

        if not table_name or not x_col or not y_col:
            return data_source

        # Ensure table is stored at top level for future edits
        data_source['table'] = table_name

        # Build new SQL
        where_clause = f"WHERE {filter_sql}" if filter_sql else ""
        order_clause = f"ORDER BY {sort_by or y_col} {sort_order.upper()}" if sort_by or y_col else ""
        limit_clause = f"LIMIT {limit}" if limit else ""

        sql = (
            f"SELECT {x_col}, {aggregation.upper()}(CAST({y_col} AS NUMERIC)) AS {y_col} "
            f"FROM {table_name} "
            f"{where_clause} "
            f"GROUP BY {x_col} "
            f"{order_clause} "
            f"{limit_clause}"
        ).strip()

        data_source['sql'] = sql
        logger.info(f"Rebuilt SQL for edit: {sql}")
        if filter_sql is not None:
            data_source['filter_sql'] = filter_sql

        return data_source

    def _invalidate_dashboard_cache(self, dashboard_id: int, user_id: str):
        """Clear cached data for a dashboard"""
        cache_key = f"{dashboard_id}_{user_id}"
        self._dashboard_cache.pop(cache_key, None)

    async def edit_component_direct(self, component_id: int, user: Any, edit_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Direct property edit: classifies the edit, optionally re-fetches data,
        regenerates Plotly config, and saves.

        Structural edits fully replace the component's data_source and
        visualization_config (matching the creation-flow structure) instead
        of partially merging, so plotly_config and all fields stay consistent.
        """
        user_id = self._get_user_id(user)

        component = self.management_service.get_component_by_id(component_id, user)
        if not component:
            return {"error": "Component not found"}

        edit_type = self._classify_edit(edit_data)

        if edit_type == "structural":
            # Rebuild data_source SQL
            new_data_source = self._rebuild_data_source(component, edit_data)

            # Re-fetch data with rebuilt SQL
            df = self._fetch_dataframe_for_component(component, new_data_source)

            if df is None or df.empty:
                return {"error": "Query returned no data after edit"}

            # Determine the chart type to use
            chart_type = edit_data.get('component_type') or component.component_type
            config = dict(component.visualization_config or {})

            # Merge edit fields into config
            for key in ('x_column', 'y_column', 'aggregation', 'sort_by', 'sort_order', 'limit'):
                if key in edit_data:
                    config[key] = edit_data[key]
            # Map x_column/y_column to x/y for visualization service
            if 'x_column' in edit_data:
                config['x'] = edit_data['x_column']
            if 'y_column' in edit_data:
                config['y'] = edit_data['y_column']
            if 'title' in edit_data:
                config['title'] = edit_data['title']
            config['chart_type'] = chart_type

            viz_data = self.visualization_service.create_visualization(
                df, chart_type, config
            )

            if viz_data and viz_data.get('chart_type') != 'error':
                chart_data = json_extractor.make_data_serializable(
                    viz_data.get('chart_data', {})
                )
                # Store plotly_config in both data_source and visualization_config
                # (matching the creation-flow structure)
                new_data_source['plotly_config'] = chart_data
                new_data_source['columns'] = list(df.columns)
                config['plotly_config'] = chart_data

            # Replace component fields directly instead of partial merge
            component.component_type = chart_type
            component.data_source = json_extractor.make_data_serializable(new_data_source)
            component.visualization_config = json_extractor.make_data_serializable(config)
            if 'title' in edit_data:
                component.title = edit_data['title']
            component.updated_at = datetime.utcnow()

            try:
                self.db.commit()
                self.db.refresh(component)
            except Exception as e:
                self.db.rollback()
                logger.error(f"Failed to save structural edit for component {component_id}: {e}")
                return {"error": f"Failed to save component: {str(e)}"}
        else:
            # Config-only edits: use management service merge (safe for non-structural changes)
            updated = self.management_service.update_component(component_id, user, edit_data)
            if not updated:
                return {"error": "Failed to update component"}
            component = updated

        # Invalidate cache
        self._invalidate_dashboard_cache(component.dashboard_id, user_id)

        return {
            "id": component.id,
            "dashboard_id": component.dashboard_id,
            "component_type": component.component_type,
            "title": component.title,
            "data_source": component.data_source,
            "visualization_config": component.visualization_config,
            "position": component.position,
            "edit_type": edit_type,
            "updated_at": component.updated_at.isoformat()
        }

    async def edit_component_with_prompt(self, component_id: int, user: Any, instruction: str) -> Dict[str, Any]:
        """
        AI-driven edit: sends current config + instruction to LLM,
        converts LLM output to a direct edit, delegates to edit_component_direct.
        """
        component = self.management_service.get_component_by_id(component_id, user)
        if not component:
            return {"error": "Component not found"}

        config = component.visualization_config or {}
        data_source = component.data_source or {}

        # Get available columns from data_source metadata or by executing SQL
        available_columns = data_source.get("columns", [])
        if not available_columns:
            df = self._fetch_dataframe_for_component(component, data_source)
            if df is not None and not df.empty:
                available_columns = list(df.columns)

        prompt = CHART_EDIT_PROMPT.format(
            title=component.title,
            chart_type=component.component_type,
            x_column=config.get('x') or config.get('x_column', 'N/A'),
            y_column=config.get('y') or config.get('y_column', 'N/A'),
            aggregation=config.get('aggregation', 'N/A'),
            sort_by=config.get('sort_by', 'N/A'),
            sort_order=config.get('sort_order', 'N/A'),
            limit=config.get('limit', 'N/A'),
            colors=config.get('colors', 'N/A'),
            orientation=config.get('orientation', 'N/A'),
            show_legend=config.get('show_legend', 'N/A'),
            show_data_labels=config.get('show_data_labels', 'N/A'),
            available_columns=', '.join(available_columns) if available_columns else 'N/A',
            instruction=instruction
        )

        response = ai_service.generate_response(prompt, "chart_edit")
        edit_fields = ai_service.extract_json_from_output(response)
        logger.info(f"LLM output for chart_edit (component {component_id}): {json.dumps(edit_fields, default=str)}")

        if not edit_fields or not isinstance(edit_fields, dict):
            return {"error": "Could not interpret the edit instruction"}

        if "error" in edit_fields:
            return {"error": edit_fields["error"]}

        # Validate column references against available columns
        if available_columns:
            for col_field in ('x_column', 'y_column', 'sort_by'):
                if col_field in edit_fields and edit_fields[col_field] not in available_columns:
                    return {"error": f"Column '{edit_fields[col_field]}' not found in available columns"}

        return await self.edit_component_direct(component_id, user, edit_fields)

    # --- Dashboard Chat Edit ---

    async def chat_edit_dashboard(self, dashboard_id: int, user: Any, instruction: str) -> Dict[str, Any]:
        """
        Dashboard-level chat edit: parse a natural language instruction into
        edit/add/remove operations across multiple components.
        """
        user_id = self._get_user_id(user)

        dashboard = self.get_dashboard_by_id(dashboard_id, user)
        if not dashboard:
            return {"success": False, "errors": ["Dashboard not found"], "results": [], "summary": "Dashboard not found"}

        components = self.get_dashboard_components(dashboard_id, user) or []
        components_map = {c.id: c for c in components}

        # Build context strings for the prompt
        components_context = self._build_components_context(components)
        tables_context = self._get_tables_context_for_chat()

        prompt = DASHBOARD_CHAT_EDIT_PROMPT.format(
            components_context=components_context,
            tables_context=tables_context,
            instruction=instruction
        )

        response = ai_service.generate_response(prompt, "dashboard_chat_edit")
        action_plan = ai_service.extract_json_from_output(response)
        logger.info(f"LLM output for dashboard_chat_edit (dashboard {dashboard_id}): {json.dumps(action_plan, default=str)[:2000]}")

        if not action_plan or not isinstance(action_plan, dict):
            return {
                "success": False,
                "operations_executed": 0,
                "summary": "Could not interpret the instruction",
                "results": [],
                "errors": ["Failed to parse AI response into an action plan"],
                "updated_components": []
            }

        operations = action_plan.get("operations", [])
        summary = action_plan.get("summary", "")

        if not operations:
            return {
                "success": True,
                "operations_executed": 0,
                "summary": summary or "No operations needed",
                "results": [],
                "errors": [],
                "updated_components": []
            }

        results = []
        errors = []

        for op in operations:
            action = op.get("action")
            try:
                if action == "edit":
                    result = await self._execute_chat_edit(op, user, components_map)
                    results.append(result)
                elif action == "add":
                    result = await self._execute_chat_add(op, dashboard, user_id)
                    results.append(result)
                elif action == "remove":
                    result = self._execute_chat_remove(op, user, components_map)
                    results.append(result)
                elif action == "replace":
                    result = await self._execute_chat_replace(op, dashboard, user, user_id, components_map)
                    results.append(result)
                else:
                    errors.append(f"Unknown action: {action}")
            except Exception as e:
                errors.append(f"Operation {action} failed: {str(e)}")

        # Invalidate cache
        self._invalidate_dashboard_cache(dashboard_id, user_id)

        # Fetch updated component list
        updated_components = self.get_dashboard_components(dashboard_id, user) or []
        updated_list = [
            {
                "id": c.id,
                "component_type": c.component_type,
                "title": c.title,
                "data_source": json_extractor.make_data_serializable(c.data_source or {}),
                "visualization_config": json_extractor.make_data_serializable(c.visualization_config or {}),
                "position": json_extractor.make_data_serializable(c.position or {})
            }
            for c in updated_components
        ]

        return {
            "success": len(errors) == 0,
            "operations_executed": len(results),
            "summary": summary,
            "results": json_extractor.make_data_serializable(results),
            "errors": errors,
            "updated_components": updated_list
        }

    def _build_components_context(self, components) -> str:
        """Build a text description of all dashboard components for the LLM prompt."""
        if not components:
            return "No components currently in the dashboard."

        lines = []
        for c in components:
            config = c.visualization_config or {}
            ds = c.data_source or {}
            line = (
                f"- ID: {c.id}, Type: {c.component_type}, Title: {c.title}, "
                f"Table: {ds.get('table', 'N/A')}, "
                f"X: {config.get('x_column') or config.get('x', 'N/A')}, "
                f"Y: {config.get('y_column') or config.get('y', 'N/A')}, "
                f"Aggregation: {config.get('aggregation', 'N/A')}"
            )
            lines.append(line)
        return "\n".join(lines)

    def _get_tables_context_for_chat(self) -> str:
        """Build table/column context from DB schema for the LLM prompt."""
        SYSTEM_TABLES = {
            "users", "user_preferences", "dashboards", "dashboard_components",
            "kpis", "alert_rules", "data_ingestion_logs", "data_sources",
            "data_transformations", "schema_mappings_db", "dashboard_creation_tasks",
            "ingestion_tasks", "unified_financial_records"
        }
        try:
            inspector = inspect(self.db.bind)
            lines = []
            for table_name in inspector.get_table_names():
                if table_name.lower() in SYSTEM_TABLES:
                    continue
                columns = [col['name'] for col in inspector.get_columns(table_name)]
                lines.append(f"Table: {table_name} | Columns: {', '.join(columns)}")
            return "\n".join(lines) if lines else "No user tables found."
        except Exception as e:
            logger.warning(f"Failed to introspect DB schema for chat context: {e}")
            return "Could not retrieve database schema."

    def _get_columns_for_table(self, table_name: str) -> List[str]:
        """Get column names for a single table via DB introspection."""
        try:
            inspector = inspect(self.db.bind)
            return [col['name'] for col in inspector.get_columns(table_name)]
        except Exception:
            return []

    async def _execute_chat_edit(self, operation: Dict, user: Any, components_map: Dict) -> Dict[str, Any]:
        """Execute a single edit operation from the chat action plan."""
        component_id = operation.get("component_id")
        changes = operation.get("changes", {})

        if not component_id or component_id not in components_map:
            raise ValueError(f"Component {component_id} not found in dashboard")

        if not changes:
            raise ValueError("No changes specified for edit operation")

        # Validate column references against actual table columns
        component = components_map[component_id]
        ds = component.data_source or {}
        table_name = ds.get("table") or ds.get("table_name")
        if table_name:
            valid_columns = self._get_columns_for_table(table_name)
            if valid_columns:
                for col_field in ("x_column", "y_column", "sort_by"):
                    if col_field in changes and changes[col_field] not in valid_columns:
                        raise ValueError(f"Column '{changes[col_field]}' does not exist in table '{table_name}'")

        result = await self.edit_component_direct(component_id, user, changes)
        if "error" in result:
            raise ValueError(result["error"])

        return {"action": "edit", "component_id": component_id, "status": "success"}

    async def _execute_chat_add(self, operation: Dict, dashboard: Any, user_id: str) -> Dict[str, Any]:
        """Execute a single add operation from the chat action plan."""
        chart_type = operation.get("chart_type", "bar")
        table_name = operation.get("table")
        title = operation.get("title", "New Chart")

        if not table_name:
            raise ValueError("No table specified for add operation")

        # Validate table exists
        valid_columns = self._get_columns_for_table(table_name)
        if not valid_columns:
            raise ValueError(f"Table '{table_name}' not found or has no columns")

        # KPI path: advanced_kpi with custom SQL returning a scalar value
        if chart_type == "advanced_kpi":
            return await self._execute_chat_add_kpi(operation, dashboard, user_id, table_name, title, valid_columns)

        # Chart path: requires x_column, y_column, aggregation
        x_column = operation.get("x_column")
        y_column = operation.get("y_column")
        aggregation = operation.get("aggregation", "sum")

        # Validate aggregation
        valid_aggregations = {"sum", "mean", "count", "min", "max", "median"}
        if aggregation not in valid_aggregations:
            raise ValueError(f"Invalid aggregation '{aggregation}'. Must be one of: {valid_aggregations}")

        if x_column and x_column not in valid_columns:
            raise ValueError(f"Column '{x_column}' does not exist in table '{table_name}'")
        if y_column and y_column not in valid_columns:
            raise ValueError(f"Column '{y_column}' does not exist in table '{table_name}'")

        # Validate chart type
        valid_chart_types = {"bar", "line", "pie", "scatter", "heatmap", "area", "histogram", "box", "table", "treemap"}
        if chart_type not in valid_chart_types:
            chart_type = "bar"

        # Build SQL
        if x_column and y_column:
            sql = (
                f"SELECT {x_column}, {aggregation.upper()}(CAST({y_column} AS NUMERIC)) AS {y_column} "
                f"FROM {table_name} "
                f"GROUP BY {x_column} "
                f"ORDER BY {aggregation.upper()}(CAST({y_column} AS NUMERIC)) DESC "
                f"LIMIT 20"
            )
        elif x_column:
            sql = f"SELECT {x_column}, COUNT(*) AS count FROM {table_name} GROUP BY {x_column} ORDER BY count DESC LIMIT 20"
            y_column = "count"
        else:
            raise ValueError("At least x_column is required for add operation")

        # Fetch data using isolated connection with statement timeout
        logger.info(f"Executing chat-add SQL for new chart '{title}': {sql}")
        try:
            engine = self.db.get_bind()
            with engine.connect() as conn:
                set_statement_timeout(conn)
                result = conn.execute(text(sql))
                columns = list(result.keys())
                rows = result.fetchall()
            df = pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=[x_column, y_column])
        except Exception as e:
            raise ValueError(f"Failed to execute SQL for new chart: {str(e)}")

        if df is None or df.empty:
            raise ValueError(f"Query returned no data for table '{table_name}'")

        # Generate visualization
        config = {
            "chart_type": chart_type,
            "x": x_column,
            "y": y_column,
            "x_column": x_column,
            "y_column": y_column,
            "aggregation": aggregation,
            "title": title,
            "interactive": True,
            "responsive": True,
            "exportable": True
        }

        viz_data = self.visualization_service.create_visualization(df, chart_type, config)

        # Build data_source with plotly config (matching creation-flow structure)
        data_source = {
            "type": "chart_data",
            "sql": sql,
            "table": table_name,
            "columns": list(df.columns),
            "interactive": True
        }
        if viz_data and viz_data.get("chart_type") != "error":
            chart_data = json_extractor.make_data_serializable(
                viz_data.get("chart_data", {})
            )
            data_source["plotly_config"] = chart_data
            config["plotly_config"] = chart_data

        safe_data_source = json_extractor.make_data_serializable(data_source)
        safe_config = json_extractor.make_data_serializable(config)

        # Create DB record
        component = DashboardComponent(
            dashboard_id=dashboard.id,
            component_type=chart_type,
            title=title,
            data_source=safe_data_source,
            visualization_config=safe_config,
            position={"section": "data_visualizations", "x": 0, "y": 0, "w": 6, "h": 6, "order": 999},
            created_by=user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        self.db.add(component)
        self.db.commit()
        self.db.refresh(component)

        return {"action": "add", "component_id": component.id, "title": title, "status": "success"}

    async def _execute_chat_add_kpi(self, operation: Dict, dashboard: Any, user_id: str, table_name: str, title: str, valid_columns: List[str]) -> Dict[str, Any]:
        """Execute a KPI add operation with custom SQL returning a scalar value."""
        sql_query = operation.get("sql_query")
        unit = operation.get("unit", "number")
        description = operation.get("description", title)

        if not sql_query:
            raise ValueError("sql_query is required for advanced_kpi add operations")

        # Execute the scalar SQL
        logger.info(f"Executing chat-add KPI SQL for '{title}': {sql_query}")
        try:
            engine = self.db.get_bind()
            with engine.connect() as conn:
                set_statement_timeout(conn)
                result = conn.execute(text(sql_query))
                rows = result.fetchall()
        except Exception as e:
            raise ValueError(f"Failed to execute KPI SQL: {str(e)}")

        value = 0.0
        if rows and len(rows[0]) > 0:
            raw_val = rows[0][0]
            try:
                value = float(raw_val) if raw_val is not None else 0.0
            except (ValueError, TypeError):
                value = 0.0

        # Format the value
        value_formatted = self.metrics_service._format_kpi_value(
            value, "big_number", unit=unit, name=title
        )

        kpi_data = {
            "name": title,
            "description": description,
            "sql_query": sql_query,
            "category": "custom",
            "priority": "medium",
            "priority_score": "2",
            "visualization_type": "big_number",
            "unit": unit,
            "source_table": table_name,
            "calculated_value": str(value),
            "value_formatted": value_formatted
        }

        data_source = {
            "type": "calculated_metric",
            "metric_id": f"chat_kpi_{dashboard.id}_{datetime.utcnow().strftime('%H%M%S')}",
            "kpi_data": kpi_data,
            "sql": sql_query,
            "table": table_name
        }

        viz_config = {
            "format": "number",
            "show_trend": True,
            "show_sparkline": True,
            "thresholds": {},
            "comparison_period": "previous_period",
            "title": title
        }

        safe_data_source = json_extractor.make_data_serializable(data_source)
        safe_config = json_extractor.make_data_serializable(viz_config)

        component = DashboardComponent(
            dashboard_id=dashboard.id,
            component_type="advanced_kpi",
            title=title,
            data_source=safe_data_source,
            visualization_config=safe_config,
            position={"section": "key_metrics", "x": 0, "y": 0, "w": 3, "h": 3, "order": 999},
            created_by=user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        self.db.add(component)
        self.db.commit()
        self.db.refresh(component)

        return {"action": "add", "component_id": component.id, "title": title, "status": "success", "value": value, "value_formatted": value_formatted}

    def _execute_chat_remove(self, operation: Dict, user: Any, components_map: Dict) -> Dict[str, Any]:
        """Execute a single remove operation from the chat action plan."""
        component_id = operation.get("component_id")

        if not component_id or component_id not in components_map:
            raise ValueError(f"Component {component_id} not found in dashboard")

        success = self.management_service.delete_component(component_id, user)
        if not success:
            raise ValueError(f"Failed to delete component {component_id}")

        return {"action": "remove", "component_id": component_id, "status": "success"}

    async def _execute_chat_replace(self, operation: Dict, dashboard: Any, user: Any, user_id: str, components_map: Dict) -> Dict[str, Any]:
        """Execute a replace operation: add new component first, then remove old one (atomic)."""
        component_id = operation.get("component_id")

        if not component_id or component_id not in components_map:
            raise ValueError(f"Component {component_id} not found in dashboard")

        # Capture the old component's position before anything changes
        old_component = components_map[component_id]
        old_position = dict(old_component.position or {"section": "data_visualizations", "x": 0, "y": 0, "w": 6, "h": 6, "order": 999})

        # Add the new component first (if this fails, the old component is preserved)
        add_result = await self._execute_chat_add(operation, dashboard, user_id)

        # Only delete old component after successful add
        if add_result.get("status") == "success":
            new_component_id = add_result["component_id"]
            self.management_service.update_component_position(new_component_id, user, old_position)

            success = self.management_service.delete_component(component_id, user)
            if not success:
                logger.warning(f"New component {new_component_id} created but failed to delete old component {component_id}")

            add_result["action"] = "replace"
            add_result["replaced_component_id"] = component_id

        return add_result

    # --- Celery Task Implementation ---
    def create_task(
        self,
        task_id: str,
        user_id: int,
        table_names: List[str],
        query: Optional[str] = None,
        dashboard_name: Optional[str] = None,
        sample_size: int = 50000
    ) -> DashboardCreationTask:
        """Create a new dashboard creation task record"""
        task = DashboardCreationTask(
            id=task_id,
            user_id=user_id,
            status=DashboardTaskStatus.PENDING,
            table_names=table_names,
            query=query,
            dashboard_name=dashboard_name,
            sample_size=sample_size,
            created_at=datetime.utcnow()
        )
        
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        
        logger.info(f"Created dashboard task record: {task_id} for user {user_id}")
        return task
    
    def get_task_by_id(self, task_id: str) -> Optional[DashboardCreationTask]:
        """Get task by ID"""
        return self.db.query(DashboardCreationTask).filter(
            DashboardCreationTask.id == task_id
        ).first()
    
    def update_task_status(
        self,
        task_id: str,
        status: DashboardTaskStatus,
        progress: Optional[int] = None,
        current_step: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> Optional[DashboardCreationTask]:
        """Update task status and progress"""
        task = self.get_task_by_id(task_id)
        if not task:
            logger.warning(f"Task {task_id} not found for status update")
            return None
        
        task.status = status
        
        if progress is not None:
            task.progress = progress
        
        if current_step is not None:
            task.current_step = current_step
        
        if error_message is not None:
            task.error_message = error_message
        
        if status == DashboardTaskStatus.PROCESSING and not task.started_at:
            task.started_at = datetime.utcnow()
        
        if status in [DashboardTaskStatus.SUCCESS, DashboardTaskStatus.FAILURE]:
            task.completed_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(task)
        
        return task
    
    def update_task_result(
        self,
        task_id: str,
        result: Dict[str, Any],
        dashboard_id: Optional[int] = None
    ) -> Optional[DashboardCreationTask]:
        """Update task with final result"""
        task = self.get_task_by_id(task_id)
        if not task:
            return None
        
        task.result = result
        task.status = DashboardTaskStatus.SUCCESS
        task.progress = 100
        task.completed_at = datetime.utcnow()
        
        if dashboard_id:
            task.dashboard_id = dashboard_id
        
        self.db.commit()
        self.db.refresh(task)
        
        logger.info(f"Task {task_id} completed successfully")
        return task
    
    def get_user_tasks(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
        status_filter: Optional[DashboardTaskStatus] = None
    ) -> List[DashboardCreationTask]:
        """Get all tasks for a user"""
        query = self.db.query(DashboardCreationTask).filter(
            DashboardCreationTask.user_id == user_id
        )
        
        if status_filter:
            query = query.filter(DashboardCreationTask.status == status_filter)
        
        return query.order_by(
            DashboardCreationTask.created_at.desc()
        ).limit(limit).offset(offset).all()
    
    def delete_old_tasks(self, days: int = 30) -> int:
        """Delete tasks older than specified days"""
        from datetime import timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        deleted = self.db.query(DashboardCreationTask).filter(
            DashboardCreationTask.created_at < cutoff_date,
            DashboardCreationTask.status.in_([DashboardTaskStatus.SUCCESS, DashboardTaskStatus.FAILURE])
        ).delete()
        
        self.db.commit()
        logger.info(f"Deleted {deleted} old dashboard tasks")
        return deleted
