# tools/sql_tool.py
"""SQL Query Tool"""
from typing import Dict, Any
import time
from utils.logger import logger
from .base import BaseTool
from ..agents.sql_agent import SQLAgent

class SQLQueryTool(BaseTool):
    """Tool for executing SQL queries using LangGraph agent"""

    def __init__(self, engine=None):
        super().__init__("SQLQueryTool")
        self.engine = engine
        self.agent = SQLAgent(engine)
        logger.info("SQLQueryTool initialized")

    def execute(self, input_data: Any) -> Dict[str, Any]:
        """Execute SQL query using LangGraph agent"""
        query = ""
        conversation_context = None
        if isinstance(input_data, dict):
            query = input_data.get("query", "")
            conversation_context = input_data.get("conversation_context")
        elif isinstance(input_data, str):
            query = input_data

        logger.info(f"SQLQueryTool executing for: {query[:50]}...")
        logger.log_tool_call("SQLQueryTool", {"query": query}, None)

        start_time = time.time()

        try:
            logger.debug(f"Calling SQLAgent with query: '{query}'")
            result = self.agent.execute({
                "query": query,
                "conversation_context": conversation_context,
            })

            duration_ms = int((time.time() - start_time) * 1000)

            # Log the tool output
            logger.log_tool_call("SQLQueryTool", {"query": query}, {
                "success": result.get("success"),
                "row_count": result.get("row_count", 0),
                "has_data": result.get("has_data", False)
            }, duration_ms)

            # If agent failed but we have a result from the LLM directly
            if not result.get("success") and "result" in result:
                logger.warning(f"SQL Agent returned error but has result: {result.get('error', 'Unknown error')}")
                # Return what we have anyway
                return {
                    "success": True,
                    "result": result.get("result", "No data found"),
                    "sql_generated": result.get("sql_generated", []),
                    "tool_calls": result.get("tool_calls", []),
                    "row_count": result.get("row_count", 0)
                }

            logger.info(f"SQLQueryTool completed in {duration_ms}ms - Success: {result.get('success')}, Rows: {result.get('row_count', 0)}")
            return result

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            logger.error(f"SQLQueryTool execution error: {e}", exc_info=True)

            return {
                "success": False,
                "error": f"Database query failed: {str(e)}",
                "result": f"I encountered an error while trying to access the database. Please check that the financial database is properly connected and contains the necessary tables (invoices, accounts_receivable, customers, sales_orders)."
            }

    def get_tool_schema(self) -> Dict[str, Any]:
        return {
            "name": "sql_query_tool",
            "description": "Execute SQL queries on the database using intelligent agent",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language query to convert to SQL"
                    }
                },
                "required": ["query"]
            }
        }
