import os
import sys

# Ensure both workspace root and backend directory are in sys.path
_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
_BACKEND = os.path.join(_ROOT, "backend")
for _p in [_ROOT, _BACKEND]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings and environment variable parser."""

    # Project Information
    APP_NAME: str = Field(default="HealOps Orchestrator", description="Application name")
    ENV: str = Field(default="development", description="Execution environment")
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")

    # Module 1 — Telemetry & Monitoring
    PROMETHEUS_URL: str = Field(
        default="http://localhost:9090",
        description="Prometheus server HTTP endpoint"
    )

    # Module 2 — Agentic Diagnostics & Ollama
    OLLAMA_BASE_URL: str = Field(
        default="http://localhost:11434",
        description="Ollama API base URL"
    )
    OLLAMA_HOST: str = Field(
        default="http://localhost:11434",
        description="Ollama host (alias used in .env)"
    )
    MODEL_NAME: str = Field(
        default="llama3",
        description="LLM model name for local inference"
    )
    OLLAMA_MODEL: str = Field(
        default="llama3",
        description="LLM model name alias used in .env"
    )
    CHROMA_DB_DIR: str = Field(
        default="./backend/module_2_diagnostics/data/chroma_db",
        description="Path to ChromaDB vector store local directory"
    )

    # Module 3 — Action Engine
    DOCKER_SOCKET_PATH: str = Field(
        default="unix://var/run/docker.sock",
        description="Docker daemon socket URI or host path"
    )

    # Module 4 — Control Portal
    CONTROL_PORTAL_HOST: str = Field(default="0.0.0.0", description="Backend API host")
    CONTROL_PORTAL_PORT: int = Field(default=8000, description="Backend API port")

    # -----------------------------------------------------------------------
    # Inter-service communication URLs
    # These MUST be declared as typed fields so pydantic-settings reads them
    # from .env. Using getattr(settings, "MODULE_X_URL", fallback) without a
    # field declaration means the value is always the fallback — never the .env.
    # -----------------------------------------------------------------------
    MODULE_1_TELEMETRY_URL: str = Field(
        default="http://localhost:8001",
        description="Module 1 Telemetry service base URL"
    )
    MODULE_2_DIAGNOSTICS_URL: str = Field(
        default="http://localhost:8002/diagnose",
        description="Module 2 Diagnostics /diagnose endpoint"
    )
    MODULE_3_ACTION_ENGINE_URL: str = Field(
        default="http://localhost:8003/api/v1/execute",
        description="Module 3 Action Engine /api/v1/execute endpoint"
    )
    MODULE_4_CONTROL_PORTAL_URL: str = Field(
        default="http://localhost:8000/api/v1/alerts/",
        description="Module 4 Control Portal alert ingestion endpoint"
    )
    MODULE_4_DIAGNOSTICS_CALLBACK_URL: str = Field(
        default="http://localhost:8000/api/v1/diagnostics/",
        description="Module 4 Control Portal diagnostics callback endpoint"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )


# Singleton settings instance
settings = Settings()