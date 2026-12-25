from __future__ import annotations

import json
import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_CORS_ORIGINS = ["http://localhost:5173"]


def parse_cors_origins() -> list[str]:
    """Read CORS_ORIGINS or AGROGUARD_CORS_ORIGINS as JSON list or comma-separated URLs."""
    raw = os.getenv("CORS_ORIGINS") or os.getenv("AGROGUARD_CORS_ORIGINS")
    if not raw or not raw.strip():
        return list(_DEFAULT_CORS_ORIGINS)

    text = raw.strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                origins = [str(item).strip() for item in parsed if str(item).strip()]
                return origins or list(_DEFAULT_CORS_ORIGINS)
        except json.JSONDecodeError:
            pass

    origins = [item.strip() for item in text.split(",") if item.strip()]
    return origins or list(_DEFAULT_CORS_ORIGINS)


class Settings(BaseSettings):
    app_name: str = "MyanGlow Plant Disease Detection API"
    app_version: str = "2.0.0"
    app_description: str = "Modular 5-Group ASEAN Plant Disease Classification Backend"
    log_level: str = "INFO"
    max_file_size_bytes: int = 8 * 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origins(self) -> list[str]:
        return parse_cors_origins()


@lru_cache
def get_settings() -> Settings:
    return Settings()
