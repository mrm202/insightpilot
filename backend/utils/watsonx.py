from typing import Dict, Any, Optional
from utils.config import settings
from utils.logger import logger
from utils.json_utils import json_extractor

try:
    from openai import AzureOpenAI, OpenAI
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False


class BaseAIService:
    """Base class with common functionality for AI services"""

    def __init__(self):
        self.task_configs = self._initialize_task_configs()

    def _get_base_token_configs(self):
        return {
            "data_analysis": {"max_completion_tokens": 1800, "temp": 0},
            "schema_mapping": {"max_completion_tokens": 1100, "temp": 0},
            "cross_domain_insights": {"max_completion_tokens": 1000, "temp": 0},
            "data_quality": {"max_completion_tokens": 500, "temp": 0},
            "dashboard_design": {"max_completion_tokens": 1000, "temp": 0},
            "log_output": {"max_completion_tokens": 500, "temp": 0},
            "schema_understanding": {"max_completion_tokens": 1200, "temp": 0},
            "kpi_generation": {"max_completion_tokens": 1000, "temp": 0},
            "header_detection": {"max_completion_tokens": 500, "temp": 0},
            "header_validation": {"max_completion_tokens": 500, "temp": 0},
            "quality_precheck": {"max_completion_tokens": 500, "temp": 0},
            "intelligent_schema_mapping": {"max_completion_tokens": 1000, "temp": 0},
            "comprehensive_data_analysis": {"max_completion_tokens": 1000, "temp": 0},
            "transformation_optimization": {"max_completion_tokens": 1000, "temp": 0},
            "transformation_strategy": {"max_completion_tokens": 1000, "temp": 0},
            "comprehensive_error_analysis": {"max_completion_tokens": 1000, "temp": 0},
            "schema_mapping_validation": {"max_completion_tokens": 800, "temp": 0},
            "data_validation": {"max_completion_tokens": 600, "temp": 0},
            "business_insights": {"max_completion_tokens": 1000, "temp": 0.3},
            "advanced_metrics_discovery": {"max_completion_tokens": 3000, "temp": 0.05},
            "default": {"max_completion_tokens": 5000, "temp": 0}
        }

    def _initialize_task_configs(self):
        base_configs = self._get_base_token_configs()
        task_configs = {}

        for task_type, config in base_configs.items():
            task_configs[task_type] = self._get_config(
                max_completion_tokens=config["max_completion_tokens"],
                temp=config["temp"]
            )

        return task_configs
    
    def _get_config(self, max_completion_tokens: int = 500, temp: float = 0.2, stop: Optional[list] = None) -> Dict[str, Any]:
        """Get configuration parameters - to be implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement _get_config")
    
    def generate_response(self, prompt: str, task_type: str = "default", model_id: Optional[str] = None) -> str:
        """Generate response - to be implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement generate_response")
    
    async def generate_response_async(self, prompt: str, task_type: str = "default", model_id: Optional[str] = None) -> str:
        """Async wrapper for generate_response"""
        return self.generate_response(prompt, task_type, model_id)

    def extract_json_from_output(self, output: str) -> dict:
        return json_extractor.extract_json_from_response(
            output,
            context="ai_service_output"
        )


class AzureService(BaseAIService):
    def __init__(self):
        # Optional OpenAI-compatible providers.
        # Priority: 100milionseek, then NVIDIA, then Azure OpenAI.
        self.use_nvidia = False
        self.use_openai_client = False

        if settings.milionseek_apikey:
            self.provider_name = "100milionseek"
            self.use_openai_client = True
            self.api_key = settings.milionseek_apikey
            self.base_url = settings.milionseek_base_url
            self.endpoint = None
            self.api_version = None
            self.model_name = settings.milionseek_model
            self.deployment_name = settings.milionseek_model
        elif settings.nvidia_apikey:
            self.provider_name = "NVIDIA"
            self.use_nvidia = True
            self.use_openai_client = True
            self.api_key = settings.nvidia_apikey
            self.base_url = settings.nvidia_base_url
            self.endpoint = None
            self.api_version = None
            self.model_name = settings.nvidia_model
            self.deployment_name = settings.nvidia_model
        else:
            self.provider_name = "Azure OpenAI"
            az = settings.azure_openai
            self.api_key = az.api_key if az else None
            self.endpoint = az.endpoint if az else None
            self.api_version = az.api_version if az else None
            self.model_name = az.model_name if az else ""
            self.deployment_name = az.deployment_name if az else ""

        # Initialize base class (which calls _get_config using the values we just set)
        super().__init__()

        if not AZURE_AVAILABLE:
            logger.error("OpenAI library not installed")
            self.client = None
            return

        if self.use_openai_client:
            try:
                self.client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.base_url
                )
            except Exception as e:
                logger.error(f"Failed to initialize {self.provider_name} client: {e}")
                self.client = None
        elif self.api_key and self.endpoint:
            try:
                self.client = AzureOpenAI(
                    api_key=self.api_key,
                    api_version=self.api_version,
                    azure_endpoint=self.endpoint
                )
                # logger.info("Azure OpenAI client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize AzureOpenAI client: {e}")
                self.client = None
        else:
            logger.warning("Azure OpenAI configuration missing")
            self.client = None

    def _initialize_task_configs(self):
        base_configs = self._get_base_token_configs()
        task_configs = {}

        for task_type, config in base_configs.items():
            increased_tokens = int(config["max_completion_tokens"] * 1.5)
            task_configs[task_type] = self._get_config(
                max_completion_tokens=increased_tokens,
                temp=config["temp"]
            )

        return task_configs
    
    def _supports_temperature(self) -> bool:
        if self.use_openai_client:
            return True
        # Azure GPT-5.2, o1, reasoning models do NOT support temperature tuning
        return not (
            "gpt-5.2" in self.model_name.lower()
            or "o1" in self.model_name.lower()
            or "reason" in self.model_name.lower()
        )
    
    
    def _get_config(self, max_completion_tokens: int = 500, temp: float = 0.2, stop: Optional[list] = None) -> Dict[str, Any]:
        if self.use_openai_client:
            params = {
                "max_tokens": max_completion_tokens,
                "temperature": temp,
            }
            if stop:
                params["stop"] = stop
            return {
                "model_id": self.model_name,
                "params": params
            }

        params = {
            "max_completion_tokens": max_completion_tokens,
        }

        if self._supports_temperature():
            params["temperature"] = temp
        else:
            # GPT-5.2 / reasoning models
            params["reasoning_effort"] = "none"
            # DO NOT set temperature at all

        if stop:
            params["stop"] = stop

        return {
            "model_id": self.model_name,
            "params": params
        }

    def generate_response(
        self,
        prompt: str,
        task_type: str = "default",
        model_id: Optional[str] = None
    ) -> str:
        if not self.client:
            return "AI service is not configured or initialized."

        config = self.task_configs.get(task_type, self.task_configs["default"])
        model_to_use = model_id if model_id else config["model_id"]

        try:
            response = self.client.chat.completions.create(
                model=model_to_use,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                **config["params"]
            )

            generated_text = response.choices[0].message.content
            # logger.info(f"OpenAI Response for {task_type}: {generated_text}")

            return generated_text

        except Exception as e:
            logger.error(f"Error calling {self.provider_name}: {e}")
            return "AI service temporarily unavailable. Please try again later."

ai_service = None 
try:
    if AZURE_AVAILABLE:
        ai_service = AzureService()
        logger.info(f"AI Service Provider: {ai_service.provider_name} ({ai_service.model_name})")
    else:
        logger.warning("Azure OpenAI not available")
        ai_service = None
except Exception as e:
    logger.error(f"Failed to initialize AI Service: {e}")
    ai_service = None