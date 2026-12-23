# utils/logger.py
import logging
import sys
import os
import json
from typing import Dict, Any, List, Optional

class CompactFormatterWithTime(logging.Formatter):
    def format(self, record):
        # Shorten log level names
        record.levelname_short = record.levelname[0]
        # Remove full path from module name
        record.module_short = record.module.split('.')[-1] if '.' in record.module else record.module
        
        return f"{self.formatTime(record)} [{record.levelname_short}] {record.module_short}: {record.getMessage()}"

class CompactFormatterNoTime(logging.Formatter):
    def format(self, record):
        # Shorten log level names
        record.levelname_short = record.levelname[0]
        # Remove full path from module name
        record.module_short = record.module.split('.')[-1] if '.' in record.module else record.module
        
        return f"[{record.levelname_short}] {record.module_short}: {record.getMessage()}"

class CustomLogger(logging.Logger):
    """
    Custom Logger class that adds domain-specific logging capabilities
    for the NLP service, Agents, and Tools.
    """
    
    def log_schema_info(self, schema_info: Dict[str, Any]):
        """Log database schema summary."""
        try:
            if not schema_info:
                self.info("No schema information available")
                return

            tables = schema_info.get("tables", {})
            total_tables = schema_info.get("total_tables", 0)

            self.info(f"Database schema has {total_tables} tables")

            for i, (table_name, details) in enumerate(tables.items()):
                if i >= 10:
                    self.info(f"...and {len(tables) - 10} more tables")
                    break

                columns = details.get("columns", [])
                col_names = [c.get("column_name", "unknown") for c in columns]
                self.debug(f"Table {table_name}: {len(columns)} columns ({', '.join(col_names[:5])}...)")
        except Exception as e:
            self.warning(f"Failed to log schema info: {e}")

    def log_tables(self, tables: List[str], counts: Dict[str, int]):
        """Log table availability and row counts."""
        try:
            self.info(f"Found {len(tables)} accessible tables")
            for table in tables:
                count = counts.get(table, "unknown")
                self.info(f"Table {table}: {count} rows")
        except Exception as e:
            self.warning(f"Failed to log table info: {e}")

    def log_agent_call(self, agent_name: str, input_data: Any, result: Any, duration_ms: Optional[int] = None):
        """Log agent execution details."""
        try:
            input_preview = str(input_data)[:200].replace('\n', ' ')

            if result and isinstance(result, dict) and result.get("success") is False:
                status = "failed"
                output_preview = str(result.get("error", "Unknown error"))
            elif result:
                status = "completed"
                output_preview = str(result)[:200].replace('\n', ' ')
            else:
                status = "starting"
                output_preview = "..."

            time_str = f" in {duration_ms}ms" if duration_ms is not None else ""

            self.info(f"Agent {agent_name} {status}{time_str}, input: {input_preview}..., output: {output_preview}...")
        except Exception as e:
            self.warning(f"Failed to log agent call: {e}")

    def log_tool_call(self, tool_name: str, input_data: Any, result: Any, duration_ms: Optional[int] = None):
        """Log tool execution details."""
        try:
            input_preview = str(input_data)[:150].replace('\n', ' ')

            if result and isinstance(result, dict) and "error" in result:
                status = "error"
                output_preview = str(result.get("error"))
            elif result is not None:
                status = "done"
                if isinstance(result, (dict, list)) and len(str(result)) > 200:
                    output_preview = f"<{type(result).__name__} size={len(result)}>"
                else:
                    output_preview = str(result)[:150].replace('\n', ' ')
            else:
                status = "running"
                output_preview = "..."

            time_str = f" ({duration_ms}ms)" if duration_ms is not None else ""

            self.info(f"Tool {tool_name} {status}{time_str}, input: {input_preview}, output: {output_preview}")
        except Exception as e:
            self.warning(f"Failed to log tool call: {e}")

# Register the custom logger class
logging.setLoggerClass(CustomLogger)

def setup_logger(name=__name__, include_time=True):
    # Ensure we get the CustomLogger class
    logger = logging.getLogger(name)
    
    # If handlers exist, just return (avoid duplicates)
    if logger.handlers:
        return logger
    
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    logger.setLevel(getattr(logging, log_level, logging.INFO))
    
    handler = logging.StreamHandler(sys.stdout)
    
    # Choose formatter based on include_time parameter
    if include_time:
        handler.setFormatter(CompactFormatterWithTime())
    else:
        handler.setFormatter(CompactFormatterNoTime())
    
    logger.addHandler(handler)
    logger.propagate = False
    
    return logger

# Create two main logger instances
logger_with_time = setup_logger('with_time', include_time=True)
logger_no_time = setup_logger('no_time', include_time=False)

# Default logger (no time for backward compatibility/cleaner console)
logger = logger_no_time

# Shortcut functions with compact logging
def debug(msg, *args, **kwargs):
    logger.debug(msg, *args, **kwargs)

def info(msg, *args, **kwargs):
    logger.info(msg, *args, **kwargs)

def warning(msg, *args, **kwargs):
    logger.warning(msg, *args, **kwargs)

def error(msg, *args, **kwargs):
    logger.error(msg, *args, **kwargs)

def log_ai_interaction(task_type: str, prompt_preview: str = "", response_preview: str = ""):
    """Compact AI interaction logging"""
    logger.info(f"AI call for {task_type}, prompt: {prompt_preview[:100]}..., response: {response_preview[:100]}...")

# Additional functions for time-based logging
def debug_time(msg, *args, **kwargs):
    logger_with_time.debug(msg, *args, **kwargs)

def info_time(msg, *args, **kwargs):
    logger_with_time.info(msg, *args, **kwargs)

def warning_time(msg, *args, **kwargs):
    logger_with_time.warning(msg, *args, **kwargs)

def error_time(msg, *args, **kwargs):
    logger_with_time.error(msg, *args, **kwargs)

def log_ai_interaction_time(task_type: str, prompt_preview: str = "", response_preview: str = ""):
    """Compact AI interaction logging with timestamp"""
    logger_with_time.info(f"AI call for {task_type}, prompt: {prompt_preview[:100]}..., response: {response_preview[:100]}...")