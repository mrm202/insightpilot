# agents/chart_agent.py
from typing import Dict, Any, Optional, List, Tuple, Union
from datetime import datetime
import json
import re
import time

from utils.logger import logger
from utils.azure_openai_llm import AzureLLMFactory
from .base import BaseAgent
from ..prompts import CHART_CONFIG_PROMPT

class ChartAgent(BaseAgent):
    """
    Agent for chart analysis and configuration generation.

    This agent uses a multi-step process:
    1. Reasoning Generation: Uses LLM to decide the best chart type.
    2. Config Construction: Builds a standard JSON configuration for the frontend.
    """

    def __init__(self):
        super().__init__("ChartAgent")

    def _initialize_llm(self, temperature: float = 0.5):
        """
        Initialize LLM for chart configuration.

        We use a balanced temperature (0.4) to allow for some creativity in
        chart titles and summaries, while maintaining strict JSON structure.
        The Factory ensures O1 models use temperature=1.0.
        """
        return AzureLLMFactory.create_llm(temperature=0.4)

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate chart configuration from structured table_data.
        Assumes visualization is required (handled by graph routing).
        """
        query = input_data.get("query", "")
        table_data = input_data.get("table_data", [])  # list of {headers, rows} dicts

        logger.info(f"ChartAgent generating visualization for query: {query[:50]}...")

        try:
            start_time = time.time()
            chart_config = self._generate_chart_config(query, table_data)
            duration_ms = int((time.time() - start_time) * 1000)

            validated = self._validate_chart_config(chart_config)

            result = {
                "should_chart": validated.get("should_chart", True),
                "chart_type": validated["chart_type"],
                "data": validated["data"],
                "config": validated["config"],
                "summary": validated.get("summary", ""),
                "reasoning": validated.get("reasoning", ""),
                "data_points": len(validated["data"]),
                "generated_at": datetime.now().isoformat(),
                "generation_time_ms": duration_ms,
            }

            logger.info(
                f"CHART_GENERATED - Type: {result['chart_type']}, "
                f"Points: {result['data_points']}, "
                f"Duration: {duration_ms}ms"
            )

            return {
                "success": True,
                "chart_config": result
            }

        except Exception as e:
            logger.error(f"ChartAgent execution error: {e}", exc_info=True)
            return {"success": False, "error": str(e), "agent": self.agent_name}

    def _format_table_data(self, table_data: List[Dict[str, Any]]) -> str:
        """
        Convert structured table_data into readable pipe-separated text for the LLM prompt.

        Each table is rendered as a header row followed by data rows, so the LLM receives
        clean tabular text rather than raw HTML.
        """
        parts = []
        for i, table in enumerate(table_data, start=1):
            headers = table.get("headers", [])
            rows = table.get("rows", [])
            if not rows:
                continue
            header_line = " | ".join(headers)
            row_lines = [
                " | ".join(str(row.get(h, "")) for h in headers)
                for row in rows
            ]
            parts.append(
                f"Table {i} ({len(rows)} rows):\n{header_line}\n" + "\n".join(row_lines)
            )
        return "\n\n".join(parts) if parts else "No data available."

    def _generate_chart_config(
            self, query: str, table_data: List[Dict[str, Any]]
        ) -> Dict[str, Any]:
            """
            Calls LLM and enforces strict JSON response.
            Raises if malformed.
            """

            formatted_data = self._format_table_data(table_data)
            prompt = CHART_CONFIG_PROMPT.format(
                query=query,
                table_data=formatted_data
            )

            prompt += (
                "\nReturn ONLY valid JSON with the following structure:\n"
                "{\n"
                '  "chart_type": string,\n'
                '  "data": [{"label": string, "value": number}],\n'
                '  "config": { "title": string },\n'
                '  "summary": string,\n'
                '  "reasoning": string\n'
                "}\n"
                "No markdown. No explanation. JSON only."
            )

            logger.debug(f"CHART_PROMPT_LENGTH - {len(prompt)} chars")

            llm = AzureLLMFactory.create_llm(temperature=0.7)

            response = llm.invoke(prompt)

            if not response or not response.content:
                raise ValueError("Empty response from LLM")

            parsed = self._parse_chart_response(response.content)

            if not parsed:
                raise ValueError("Failed to parse chart JSON from LLM")

            return parsed

    def _parse_chart_response(self, content: str) -> Dict[str, Any]:
        content = content.strip()

        # Remove markdown fences
        content = re.sub(r"```json|```", "", content).strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON from LLM: {e}")
            raise

    def _validate_chart_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate chart data structure and ensure frontend compatibility.
        """
        # Validate Data Array
        if not config.get("data") or not isinstance(config["data"], list) or len(config["data"]) < 1:
            logger.warning("Insufficient data points for chart generation.")
            config["should_chart"] = False
            return config

        # Validate Data Points
        valid_data = []
        for i, item in enumerate(config["data"]):
            # Ensure label exists
            if "label" not in item:
                item["label"] = f"Item {i+1}"
                logger.debug(f"Added missing label for item {i+1}")

            # Ensure value is numeric
            if "value" not in item:
                item["value"] = 0
                logger.debug(f"Added missing value for item {i+1}")

            # Clean formatting (e.g., remove currency symbols if string)
            if isinstance(item["value"], str):
                try:
                    clean_val = re.sub(r'[^\d.-]', '', item["value"])
                    item["value"] = float(clean_val)
                    logger.debug(f"Converted string value to float: {clean_val}")
                except ValueError:
                    item["value"] = 0
                    logger.debug(f"Failed to convert value, set to 0: {item['value']}")

            valid_data.append(item)

        config["data"] = valid_data

        # Validate Config Object
        if "config" not in config:
            config["config"] = {}
            logger.debug("Added missing config object")

        # Ensure titles exist
        if "title" not in config["config"]:
            config["config"]["title"] = "Data Visualization"
            logger.debug("Added default chart title")

        logger.debug(f"Chart config validated. Type: {config.get('chart_type')}, Data points: {len(valid_data)}")
        return config
