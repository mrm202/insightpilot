import re
from typing import Dict, Any, List
from datetime import datetime

class DashboardLayoutService:
    def __init__(self):
        pass

    @staticmethod
    def _extract_table_from_sql(sql: str) -> str:
        """Extract the primary table name from a SQL query."""
        if not sql:
            return ""
        match = re.search(r'\bFROM\s+([a-zA-Z0-9_]+)', sql, re.IGNORECASE)
        return match.group(1) if match else ""

    async def generate_layout(self, analysis_result: Dict[str, Any], user_id: str, strategy: str = "intelligent", dashboard_type: str = "standard") -> Dict[str, Any]:
        """Generate dashboard layout based on strategy"""
        layout_methods = {
            "intelligent": self._generate_intelligent_layout,
            "strategic": self._generate_strategic_layout,
            "predictive": self._generate_predictive_layout
        }
        
        method = layout_methods.get(strategy, self._generate_intelligent_layout)
        return await method(analysis_result, user_id, dashboard_type)
    
    async def _generate_intelligent_layout(self, analysis_result: Dict[str, Any], user_id: str, dashboard_type: str = "standard") -> Dict[str, Any]:
        """Generate intelligent dashboard layout based on analysis"""
        metrics = analysis_result.get("enhanced_metrics", {}).get("kpis", [])
        
        # Retrieve the full configurations which contain the Plotly data
        recommendations = analysis_result.get("advanced_visualizations", {}).get("chart_recommendations", [])
        viz_configs = analysis_result.get("advanced_visualizations", {}).get("visualization_configurations", [])
        
        # Create a lookup map for configurations by chart_id
        config_map = {str(cfg.get("chart_id")): cfg for cfg in viz_configs}

        insights = analysis_result.get("strategic_business_insights", {}).get("key_insights", [])
        
        layout = {
            "grid_columns": 12,
            "grid_gap": "20px",
            "sections": [],
            "components": [],
            "metadata": {
                "generated_at": datetime.utcnow().isoformat(),
                "total_kpis": min(len(metrics), 4), # Reflect actual limit in metadata
                "total_visualizations": min(len(recommendations), 4), # Reflect actual limit
                "user_id": user_id,
                "layout_strategy": "intelligent_placement",
                "dashboard_type": dashboard_type
            },
            "theming": self._get_theming_for_dashboard_type(dashboard_type)
        }
        
        if insights:
            layout["sections"].append({
                "id": "executive_summary",
                "title": "Executive Summary",
                "columns": 12,
                "background": "light",
                "components": []
            })

        if metrics:
            layout["sections"].append({
                "id": "key_metrics",
                "title": "Key Performance Indicators",
                "columns": 12,
                "background": "white",
                "components": []
            })
            
            # Filter out zero-value KPIs (safety net - metrics_service should already filter)
            meaningful_kpis = []
            for kpi in metrics:
                val = kpi.get("calculated_value")
                if val is None:
                    continue
                try:
                    if float(val) == 0.0:
                        continue
                except (ValueError, TypeError):
                    continue
                meaningful_kpis.append(kpi)

            # Limit to top 4 KPIs
            top_kpis = sorted(meaningful_kpis, key=lambda x: x.get("priority_score", 0), reverse=True)[:4]
            
            for i, kpi in enumerate(top_kpis):
                # Width 3 means 4 items fill the 12-column grid perfectly (3 * 4 = 12)
                col_width = 3
                row = 0  # Place all 4 in the first row
                col = i * 3
                
                sql_query = kpi.get("sql_query", "")
                layout["components"].append({
                    "component_type": "advanced_kpi",
                    "component_id": f"kpi_{i}",
                    "title": kpi.get("name", f"KPI {i+1}"),
                    "data_source": {
                        "type": "calculated_metric",
                        "metric_id": f"metric_{i}",
                        "kpi_data": kpi,
                        "sql": sql_query,
                        "table": kpi.get("source_table", "") or self._extract_table_from_sql(sql_query)
                    },
                    "config": {
                        "format": kpi.get("format", "number"),
                        "show_trend": True,
                        "show_sparkline": True,
                        "thresholds": kpi.get("thresholds", {}),
                        "comparison_period": "previous_period",
                        "title": kpi.get("name", f"KPI {i+1}")
                    },
                    "position": {
                        "section": "key_metrics",
                        "x": col,
                        "y": row,
                        "w": col_width,
                        "h": 3
                    }
                })
        
        # Visualization Section
        if recommendations:
            layout["sections"].append({
                "id": "data_visualizations",
                "title": "Data Analysis & Insights",
                "columns": 12,
                "background": "white",
                "components": []
            })
            
            # Limit to top 4 visualizations
            for i, viz_rec in enumerate(recommendations[:4]):
                priority = viz_rec.get("priority", "medium")
                chart_id = str(viz_rec.get("chart_id"))

                # Retrieve the full config with Plotly data
                full_config = config_map.get(chart_id, {})

                # Intelligent sizing based on 4 items (likely 2x2 grid)
                if priority == "high":
                    width, height = 6, 6
                elif priority == "medium":
                    width, height = 6, 6 # Make medium charts full half-width for better visibility
                else:
                    width, height = 6, 4

                # Determine position (2 columns of charts)
                row = i // 2
                col = (i % 2) * 6 # 0 or 6 (left or right half)

                # Check if we have the plotly config
                plotly_data = full_config.get("plotly_config", {})

                # Extract column info from recommendation for editability
                x_axis_raw = viz_rec.get("x_axis", {})
                y_axis_raw = viz_rec.get("y_axis", {})
                x_col = x_axis_raw.get("column", "") if isinstance(x_axis_raw, dict) else str(x_axis_raw) if x_axis_raw else ""
                y_col = y_axis_raw.get("column", "") if isinstance(y_axis_raw, dict) else str(y_axis_raw) if y_axis_raw else ""
                agg = y_axis_raw.get("aggregation", "sum") if isinstance(y_axis_raw, dict) else "sum"
                sql_query = viz_rec.get("sql_query", "")
                table_name = self._extract_table_from_sql(sql_query)
                chart_title = viz_rec.get("title", f"Visualization {i+1}")
                chart_type = viz_rec.get("chart_type", "bar")

                layout["components"].append({
                    "component_type": chart_type,
                    "component_id": f"viz_{i}",
                    "title": chart_title,
                    "data_source": {
                        "type": "chart_data",
                        "sql": sql_query,
                        "table": table_name,
                        "columns": [c for c in [x_col, y_col] if c],
                        "plotly_config": plotly_data,
                        "interactive": True
                    },
                    "config": {
                        "chart_type": chart_type,
                        "x": x_col,
                        "y": y_col,
                        "x_column": x_col,
                        "y_column": y_col,
                        "aggregation": agg,
                        "title": chart_title,
                        "interactive": True,
                        "responsive": True,
                        "exportable": True,
                        "plotly_config": plotly_data
                    },
                    "position": {
                        "section": "data_visualizations",
                        "x": col,
                        "y": row * height,
                        "w": width,
                        "h": height
                    }
                })

        if insights:
             layout["sections"].append({
                "id": "strategic_insights",
                "title": "Strategic Insights",
                "columns": 12,
                "background": "lightblue",
                "components": [
                    {
                        "component_type": "insights_panel",
                        "component_id": "insights_main",
                        "title": "Key Business Insights",
                        "data_source": {
                            "type": "insights_data",
                            "insights": insights[:5]
                        },
                        "config": {
                            "display_mode": "bullet_list",
                            "interactive": False,
                            "expandable": False
                        },
                        "position": {
                            "section": "strategic_insights",
                            "x": 0,
                            "y": 0,
                            "w": 12,
                            "h": 4
                        }
                    }
                ]
            })
        
        return layout
    
    async def _generate_strategic_layout(self, strategic_analysis: Dict[str, Any], user_id: str, dashboard_type: str) -> Dict[str, Any]:
        """Generate strategic layout for different dashboard types"""
        layout_templates = {
            "executive": {
                "grid_columns": 12,
                "emphasis": "high_level_kpis",
                "visualization_density": "low",
                "interaction_level": "minimal"
            },
            "operational": {
                "grid_columns": 12,
                "emphasis": "detailed_metrics",
                "visualization_density": "high",
                "interaction_level": "high"
            },
            "financial": {
                "grid_columns": 12,
                "emphasis": "financial_metrics",
                "visualization_density": "medium",
                "interaction_level": "medium"
            },
            "marketing": {
                "grid_columns": 12,
                "emphasis": "campaign_metrics",
                "visualization_density": "medium",
                "interaction_level": "high"
            }
        }
        
        template = layout_templates.get(dashboard_type, layout_templates["executive"])
        
        layout = {
            "grid_columns": template["grid_columns"],
            "dashboard_type": dashboard_type,
            "layout_strategy": f"strategic_{dashboard_type}",
            "sections": [],
            "components": [],
            "theming": self._get_theming_for_dashboard_type(dashboard_type)
        }
        
        return layout
    
    async def _generate_predictive_layout(self, predictive_analysis: Dict[str, Any], user_id: str, dashboard_type: str = "predictive") -> Dict[str, Any]:
        """Generate layout for predictive dashboard"""
        layout = {
            "grid_columns": 12,
            "dashboard_type": "predictive",
            "sections": [
                {
                    "id": "forecast_overview",
                    "title": "Forecast Overview",
                    "columns": 12,
                    "components": []
                },
                {
                    "id": "predictive_models",
                    "title": "Predictive Models",
                    "columns": 12,
                    "components": []
                },
                {
                    "id": "scenario_analysis",
                    "title": "What-If Scenarios",
                    "columns": 12,
                    "components": []
                }
            ],
            "components": [],
            "theming": self._get_theming_for_dashboard_type("predictive")
        }
        
        return layout

    def _get_theming_for_dashboard_type(self, dashboard_type: str) -> Dict[str, Any]:
        """Get theming configuration based on dashboard type"""
        themes = {
            "executive": {
                "color_scheme": "corporate_blue",
                "font_family": "Arial, sans-serif",
                "font_size": "medium",
                "border_radius": "4px",
                "shadow_intensity": "subtle",
                "visual_density": "low",
                "animation_level": "minimal"
            },
            "operational": {
                "color_scheme": "operational_green",
                "font_family": "Roboto, sans-serif",
                "font_size": "small",
                "border_radius": "2px",
                "shadow_intensity": "none",
                "visual_density": "high",
                "animation_level": "moderate"
            },
            "financial": {
                "color_scheme": "financial_gold",
                "font_family": "Times New Roman, serif",
                "font_size": "medium",
                "border_radius": "0px",
                "shadow_intensity": "none",
                "visual_density": "medium",
                "animation_level": "minimal"
            },
            "predictive": {
                "color_scheme": "predictive_purple",
                "font_family": "Courier New, monospace",
                "font_size": "small",
                "border_radius": "8px",
                "shadow_intensity": "medium",
                "visual_density": "medium",
                "animation_level": "moderate"
            },
            "marketing": {
                "color_scheme": "marketing_orange",
                "font_family": "Open Sans, sans-serif",
                "font_size": "medium",
                "border_radius": "6px",
                "shadow_intensity": "medium",
                "visual_density": "medium",
                "animation_level": "high"
            }
        }
        return themes.get(dashboard_type, themes["executive"])