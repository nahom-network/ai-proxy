"""Application configuration using pydantic-settings."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────
    APP_NAME: str = "AI Gateway Proxy"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "production"

    # ── Database ─────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://gateway:gateway@localhost:5432/gateway"

    # ── Redis ────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Security ─────────────────────────────────────────────────────────
    ENCRYPTION_KEY: str = ""
    ADMIN_API_KEY: str = ""

    # ── Request limits ───────────────────────────────────────────────────
    REQUEST_TIMEOUT_SECONDS: int = 120
    MAX_REQUEST_SIZE_MB: int = 10
    MAX_CONCURRENT_REQUESTS: int = 100

    # ── Logging ──────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"

    # ── CORS ─────────────────────────────────────────────────────────────
    CORS_ORIGINS: str = '["*"]'

    # ── Rate Limiting ────────────────────────────────────────────────────
    RATE_LIMIT_DEFAULT_RPM: int = 60
    RATE_LIMIT_DEFAULT_RPD: int = 1000

    # ── Trusted hosts ────────────────────────────────────────────────────
    TRUSTED_HOSTS: str = '["*"]'

    # ── Provider base URLs (internal exe.dev gateway) ────────────────────
    PROVIDER_BASE_URLS: dict[str, str] = {
        "openai": "http://169.254.169.254/gateway/llm/openai/",
        "anthropic": "http://169.254.169.254/gateway/llm/anthropic/",
        "fireworks": "http://169.254.169.254/gateway/llm/fireworks/",
    }

    @model_validator(mode="after")
    def _auto_generate_encryption_key(self) -> "Settings":
        """Generate a Fernet key if none is provided."""
        if not self.ENCRYPTION_KEY:
            self.ENCRYPTION_KEY = Fernet.generate_key().decode()
        return self

    @model_validator(mode="after")
    def _auto_generate_admin_key(self) -> "Settings":
        """Generate admin API key if none is provided."""
        if not self.ADMIN_API_KEY:
            import secrets
            self.ADMIN_API_KEY = f"admin_{secrets.token_urlsafe(32)}"
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        if isinstance(self.CORS_ORIGINS, list):
            return self.CORS_ORIGINS
        try:
            return json.loads(self.CORS_ORIGINS)
        except (json.JSONDecodeError, TypeError):
            return ["*"]

    @property
    def trusted_hosts_list(self) -> list[str]:
        if isinstance(self.TRUSTED_HOSTS, list):
            return self.TRUSTED_HOSTS
        try:
            return json.loads(self.TRUSTED_HOSTS)
        except (json.JSONDecodeError, TypeError):
            return ["*"]

    @property
    def max_request_size_bytes(self) -> int:
        return self.MAX_REQUEST_SIZE_MB * 1024 * 1024

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.lower() in ("development", "dev", "local")


@lru_cache
def get_settings() -> Settings:
    """Cached singleton for application settings."""
    return Settings()
