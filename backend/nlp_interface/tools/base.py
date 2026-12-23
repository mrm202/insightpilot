# nlp_interface/tools/base.py

"""
Base tool classes with enhanced logging
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import time

from utils.logger import logger

class BaseTool(ABC):
    """Base class for all agent tools with enhanced logging"""

    def __init__(self, tool_name: str = None):
        self.tool_name = tool_name or self.__class__.__name__
        logger.info(f"BaseTool '{self.tool_name}' initialized")

    @abstractmethod
    def execute(self, input_data: Any) -> Dict[str, Any]:
        """Execute the tool"""
        pass

    @abstractmethod
    def get_tool_schema(self) -> Dict[str, Any]:
        """Get tool schema for LangGraph"""
        pass

    def validate_input(self, input_data: Any) -> bool:
        """Validate input before execution"""
        logger.debug(f"Validating input for tool '{self.tool_name}'")
        if not input_data:
            logger.warning(f"Tool '{self.tool_name}' received empty input")
            return False
        return True

    def handle_error(self, error: Exception) -> Dict[str, Any]:
        """Handle tool execution errors"""
        logger.error(f"{self.tool_name} error: {str(error)}", exc_info=True)
        return {
            "success": False,
            "error": str(error),
            "tool": self.tool_name,
            "timestamp": time.time()
        }
