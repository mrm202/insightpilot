"""
Chart Analysis Tool with Enhanced Logging
"""
from typing import Dict, Any, List, Optional
import time
from utils.logger import logger
from .base import BaseTool
from ..agents.chart_agent import ChartAgent

class ChartAnalysisTool(BaseTool):
    """Tool for analyzing and creating charts"""

    def __init__(self):
        super().__init__("ChartAnalysisTool")
        self.agent = ChartAgent()
        logger.info("ChartAnalysisTool initialized")

    def execute(self, input_data: Any) -> Dict[str, Any]:
        """Execute the tool"""
        if isinstance(input_data, dict):
            query = input_data.get("query", "")
            table_data = input_data.get("table_data", [])
        else:
            logger.warning("Invalid input format for ChartAnalysisTool")
            return {"error": "Invalid input format"}

        logger.info(f"ChartAnalysisTool executing for query: {query[:50]}...")
        logger.log_tool_call("ChartAnalysisTool", {"query": query[:50], "table_count": len(table_data)}, None)

        start_time = time.time()
        result = self.analyze(query, table_data)
        duration_ms = int((time.time() - start_time) * 1000)

        logger.log_tool_call("ChartAnalysisTool",
                           {"query": query[:50], "table_count": len(table_data)},
                           {"has_chart": result is not None},
                           duration_ms)

        return {"chart_config": result} if result else {"chart_config": None}

    def analyze(self, query: str, table_data: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Analyze structured table_data and return chart config if a chart should be created."""
        logger.info(f"Chart analysis for query: {query[:50]}...")
        logger.debug(f"Table data rows for chart analysis: {sum(len(t.get('rows', [])) for t in table_data)}")

        start_time = time.time()
        result = self.agent.execute({
            "query": query,
            "table_data": table_data,
        })
        duration_ms = int((time.time() - start_time) * 1000)

        logger.info(f"ChartAgent completed in {duration_ms}ms")

        if result.get("success"):
            chart_config = result.get("chart_config", {})
            if chart_config.get("should_chart"):
                logger.info(f"Chart generated: {chart_config.get('chart_type')} with {chart_config.get('data_points', 0)} data points")
                return chart_config

        logger.info("No chart generated based on analysis")
        return None

    def get_tool_schema(self) -> Dict[str, Any]:
        return {
            "name": "chart_analysis_tool",
            "description": "Analyze data and create chart configurations",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Original user query"
                    },
                    "table_data": {
                        "type": "array",
                        "description": "Structured table data (list of {headers, rows} dicts) to analyze"
                    }
                },
                "required": ["query", "table_data"]
            }
        }
