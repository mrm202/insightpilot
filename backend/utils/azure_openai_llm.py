"""
Centralized Azure OpenAI LLM factory.
Model-specific constraints (temperature, streaming, kwargs) are driven by
explicit config fields rather than runtime heuristics.
"""

from typing import Any, Dict, NamedTuple, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import AzureChatOpenAI, ChatOpenAI

from utils.config import get_settings
from utils.logger import logger


class _ResolvedModel(NamedTuple):
    """Resolved per-model configuration used to build AzureChatOpenAI."""
    deployment_name: str
    api_version: str
    is_reasoning: bool


class AzureLLMFactory:
    """Factory for creating Azure OpenAI chat models."""

    # Change this to switch the default model used when no deployment_name is given.
    DEFAULT_DEPLOYMENT: str = "gpt-5.2-chat"

    # Maps deployment names to AzureOpenAIConfig attribute names.
    DEPLOYMENT_CONFIG_MAP: Dict[str, str] = {
        "gpt-5.2-chat": "gpt_5_2_chat",
        "grok-3-mini":  "grok_3_mini",
        "gpt-4o":       "gpt_4o",
    }

    @classmethod
    def _resolve_model(cls, deployment_name: Optional[str]) -> _ResolvedModel:
        """
        Return deployment_name, api_version, and is_reasoning for the requested model.

        Looks up the effective deployment name in DEPLOYMENT_CONFIG_MAP.
        Falls back to primary settings for any unrecognised name.
        """
        az = get_settings().azure_openai
        effective = deployment_name or cls.DEFAULT_DEPLOYMENT

        if effective in cls.DEPLOYMENT_CONFIG_MAP:
            cfg = getattr(az, cls.DEPLOYMENT_CONFIG_MAP[effective])
            return _ResolvedModel(
                deployment_name=cfg.deployment_name,
                api_version=cfg.api_version,
                is_reasoning=cfg.is_reasoning,
            )

        return _ResolvedModel(
            deployment_name=az.deployment_name,
            api_version=az.api_version,
            is_reasoning=az.is_reasoning,
        )

    @classmethod
    def create_llm(
        cls,
        temperature: float = 0.7,
        streaming: bool = True,
        max_retries: int = 3,
        request_timeout: int = 60,
        deployment_name: Optional[str] = None,
        model_kwargs: Optional[Dict[str, Any]] = None,
        verbose: bool = False,
    ) -> BaseChatModel:
        """Create a configured AzureChatOpenAI instance.

        Args:
            deployment_name: Deployment name to use ("grok-3-mini", "gpt-4o",
                             "gpt-5.2-chat"). Defaults to "gpt-5.2-chat".
        """
        settings = get_settings()

        # Optional 100milionseek provider: when its key is set, use it instead of NVIDIA/Azure.
        if settings.milionseek_apikey:
            logger.info(f"Using 100milionseek AI model: {settings.milionseek_model}")
            return ChatOpenAI(
                base_url=settings.milionseek_base_url,
                api_key=settings.milionseek_apikey,
                model=settings.milionseek_model,
                temperature=temperature,
                streaming=streaming,
                max_retries=max_retries,
                timeout=request_timeout,
                model_kwargs=dict(model_kwargs or {}),
                verbose=verbose,
            )

        # Optional NVIDIA provider: when NVIDIA_APIKEY is set, use it instead of Azure.
        if settings.nvidia_apikey:
            logger.info(f"Using NVIDIA AI model: {settings.nvidia_model}")
            return ChatOpenAI(
                base_url=settings.nvidia_base_url,
                api_key=settings.nvidia_apikey,
                model=settings.nvidia_model,
                temperature=temperature,
                streaming=streaming,
                max_retries=max_retries,
                timeout=request_timeout,
                model_kwargs=dict(model_kwargs or {}),
                verbose=verbose,
            )

        az = settings.azure_openai
        if az is None:
            raise ValueError(
                "No AI provider configured. Set 100milionseek_apikey_kgp, NVIDIA_APIKEY or Azure OpenAI settings in backend/.env"
            )

        resolved = cls._resolve_model(deployment_name)

        if not resolved.deployment_name:
            raise ValueError("Azure OpenAI deployment name is missing in settings")

        # Apply reasoning-model constraints where required
        if resolved.is_reasoning:
            temperature = 1.0
            if "preview" in resolved.deployment_name.lower():
                streaming = False
            kwargs: Dict[str, Any] = dict(model_kwargs or {})
            if "max_tokens" in kwargs:
                kwargs["max_completion_tokens"] = kwargs.pop("max_tokens")
            for key in ("presence_penalty", "frequency_penalty", "logprobs", "top_logprobs"):
                kwargs.pop(key, None)
        else:
            kwargs = dict(model_kwargs or {})

        try:
            return AzureChatOpenAI(
                azure_endpoint=az.endpoint,
                api_key=az.api_key,
                api_version=resolved.api_version,
                deployment_name=resolved.deployment_name,
                temperature=temperature,
                streaming=streaming,
                max_retries=max_retries,
                timeout=request_timeout,
                model_kwargs=kwargs,
                verbose=verbose,
            )
        except Exception as exc:
            logger.exception("Azure LLM initialization failed")
            raise exc

    @classmethod
    def create_structured_llm(
        cls,
        schema: Any,
        temperature: float = 0.0,
        deployment_name: Optional[str] = None,
    ):
        """Create a model with structured output support."""
        llm = cls.create_llm(
            temperature=temperature,
            streaming=False,
            deployment_name=deployment_name,
        )
        return llm.with_structured_output(schema)
