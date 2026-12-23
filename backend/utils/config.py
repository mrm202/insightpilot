# config.py
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional
from functools import lru_cache


class AzureModelDeployment(BaseModel):
    """Config for an additional Azure OpenAI model deployment (shares endpoint & api_key with primary)."""
    deployment_name: str
    api_version: str = "2024-12-01-preview"
    is_reasoning: bool = False


class AzureOpenAIConfig(BaseModel):
    """Azure OpenAI service configuration"""
    api_key: str
    endpoint: str = "https://shiva-mktm6r56-eastus2.cognitiveservices.azure.com/"
    api_version: str = "2024-12-01-preview"
    deployment_name: str = "gpt-5.2-chat"
    model_name: str = "gpt-5.2-chat"
    is_reasoning: bool = True  # gpt-5.2-chat requires reasoning-model constraints

    # Additional model deployments (share endpoint and api_key with primary)
    gpt_5_2_chat: AzureModelDeployment = AzureModelDeployment(
        deployment_name="gpt-5.2-chat",
        api_version="2024-12-01-preview",
        is_reasoning=True,
    )
    grok_3_mini: AzureModelDeployment = AzureModelDeployment(
        deployment_name="grok-3-mini",
        api_version="2024-12-01-preview",
    )
    gpt_4o: AzureModelDeployment = AzureModelDeployment(
        deployment_name="gpt-4o",
        api_version="2024-12-01-preview",
    )


class Settings(BaseSettings):
    """Application settings and configurations"""
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.dev", ".env.prod"),
        env_nested_delimiter="__",
        extra="ignore",
        case_sensitive=False
    )

    # Database
    database_url: str = "sqlite:///./finance_ai.db"

    # Authentication
    secret_key: str
    algorithm: str = "HS256"

    # Environment
    environment: str = "development"
    reset_database_on_startup: bool = False

    # CORS
    allowed_origins: List[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:8000", 
            "https://staging.d2d5troc3fylnj.amplifyapp.com",
            "https://app.neuralledger.co",
            "https://www.app.neuralledger.co"
        ]
    )

    # Celery
    celery_broker_url: str
    celery_result_backend: str

    # Session Configuration for NLP module
    max_session_history: int = Field(default=10, ge=1, le=1000)
    session_timeout_minutes: int = Field(default=1440, ge=1)
    session_redis_url: str = "redis://localhost:6379"
    
    # Service configurations
    # Azure OpenAI is optional when another AI provider is configured.
    azure_openai: Optional[AzureOpenAIConfig] = None

    # Optional 100milionseek AI provider (OpenAI-compatible API).
    # When 100milionseek_apikey_kgp is set, it is used instead of NVIDIA and Azure.
    milionseek_apikey: Optional[str] = Field(
        default=None, validation_alias="100milionseek_apikey_kgp"
    )
    milionseek_base_url: str = "https://100milionseek.top/v1"
    milionseek_model: str = "deepseek-v4.1-flash-free"

    # Optional NVIDIA AI provider (OpenAI-compatible API).
    # When NVIDIA_APIKEY is set, it is used instead of Azure OpenAI.
    nvidia_apikey: Optional[str] = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"

    # --- EMAIL CONFIGURATION (ADDED) ---
    smtp_enabled: bool = True
    mail_username: str = Field(default="", description="Email address for SMTP login")
    mail_password: str = Field(default="", description="App Password for SMTP")
    mail_server: str = Field(default="smtp.gmail.com")
    mail_port: int = Field(default=587)
    mail_from: str = Field(default="mularam.iitkgp@gmail.com")
    mail_starttls: bool = True


@lru_cache()
def get_settings() -> Settings:
    """Cached settings getter - maintains compatibility with original code"""
    try:
        return Settings()
    except Exception as e:
        raise RuntimeError(f"Failed to initialize settings: {e}") from e


# For backward compatibility - maintain the original settings instance if any module expects it
try:
    settings = get_settings()
except Exception as e:
    raise RuntimeError(f"Failed to initialize application settings: {e}") from e