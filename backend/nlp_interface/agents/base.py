"""
Base Agent Module - Optimized version with enhanced logging.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime
import time
import json
from langchain_core.language_models.chat_models import BaseChatModel

from utils.config import get_settings
from utils.logger import logger
from utils.azure_openai_llm import AzureLLMFactory

class BaseAgent(ABC):
    """
    Abstract Base Class for all specialized agents - Optimized version.
    """

    def __init__(self, agent_name: str = None):
        self.settings = get_settings()
        self.agent_name = agent_name or self.__class__.__name__
        self.logger = logger
        self.logger.info(f"Agent '{self.agent_name}' initialized successfully.")

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """
        Validate the input data before execution.
        """
        if not input_data or len(input_data.keys()) == 0:
            self.logger.warning(f"Agent '{self.agent_name}' received invalid input data.")
            return False
        return True

    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's core logic - must be implemented by subclasses.
        """
        pass

    def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Wrapper method to run execution with timing and validation.
        """
        start_time = time.time()

        # Log agent input
        self.logger.log_agent_call(self.agent_name, input_data, None)

        # Validate input
        is_valid = self.validate_input(input_data)
        if not is_valid:
            error_result = {
                "success": False,
                "error": "Invalid input data",
                "agent": self.agent_name
            }
            self.logger.log_agent_call(self.agent_name, input_data, error_result,
                                      int((time.time() - start_time) * 1000))
            return error_result

        # Execute
        self.logger.info(f"Agent '{self.agent_name}' starting execution...")
        result = self.execute(input_data)

        # Add execution metadata
        duration_ms = int((time.time() - start_time) * 1000)
        result["execution_metadata"] = {
            "agent": self.agent_name,
            "start_time": datetime.now().isoformat(),
            "duration_ms": duration_ms,
            "success": True
        }

        # Log agent output
        self.logger.log_agent_call(self.agent_name, input_data, result, duration_ms)

        self.logger.info(f"Agent '{self.agent_name}' completed in {duration_ms}ms")
        return result
