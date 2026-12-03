"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings sourced from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Intelligent Medical Record Analysis Platform"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        default="sqlite:///./medical_records.db",
        description="SQLAlchemy database connection URL read from DATABASE_URL.",
    )

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    seed_synthetic_data: bool = False
    allow_reset: bool = False

    llm_provider: str = Field(
        default="mock",
        description="Extraction provider: 'mock' (default offline), 'openai', 'gemini', or 'auto'.",
    )
    llm_api_key: str | None = Field(
        default=None,
        description="API key for external LLM extraction/explanation provider, read from LLM_API_KEY.",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="Model identifier used when an external LLM provider is active.",
    )
    llm_base_url: str | None = Field(
        default=None,
        description="Optional override base URL for OpenAI-compatible LLM endpoints.",
    )
    llm_timeout_seconds: float = Field(
        default=60.0,
        ge=1.0,
        le=120.0,
        description="HTTP timeout in seconds for external LLM API calls.",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Support either a JSON array or comma-separated origin string."""
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                import json

                parsed = json.loads(raw)
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("CORS_ORIGINS must be a list or comma-separated string.")

    @model_validator(mode="after")
    def _configure_vercel_serverless_defaults(self) -> "Settings":
        """Use writable /tmp SQLite storage and Vercel origin when running on Vercel."""
        if os.environ.get("VERCEL"):
            if self.database_url == "sqlite:///./medical_records.db":
                self.database_url = "sqlite:////tmp/medical_records.db"
            vercel_url = (os.environ.get("VERCEL_URL") or "").strip().rstrip("/")
            if vercel_url:
                origin = vercel_url if vercel_url.startswith("http") else f"https://{vercel_url}"
                if origin not in self.cors_origins:
                    self.cors_origins.append(origin)
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
