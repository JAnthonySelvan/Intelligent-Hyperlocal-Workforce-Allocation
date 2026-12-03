"""Application settings loaded from environment variables and optional .env file."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal, Mapping

from pydantic import BaseModel, Field, field_validator

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_ROOT / ".env"


def _parse_env_value(raw_value: str) -> str:
    """Normalize an env value by stripping matching outer quotes and post-quote comments."""
    value = raw_value.strip()
    if value and value[0] in {'"', "'"}:
        quote = value[0]
        closing_idx = value.find(quote, 1)
        if closing_idx != -1:
            trailing = value[closing_idx + 1 :].strip()
            if not trailing or trailing.startswith("#"):
                return value[1:closing_idx]
    return value


def parse_env_file(env_path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE lines from an optional .env file."""
    if not env_path.is_file():
        return {}

    parsed: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if len(key) > 6 and key.startswith("export") and key[6].isspace():
            key = key[6:].strip()
        value = _parse_env_value(value)
        if key:
            parsed[key] = value
    return parsed


class Settings(BaseModel):
    """Validated runtime settings for the FastAPI main backend foundation."""

    app_name: str = Field(
        default="Intelligent Hyperlocal Workforce Allocation API",
        min_length=1,
    )
    app_version: str = Field(default="0.1.0", min_length=1)
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8001, ge=1, le=65535)
    ml_service_base_url: str = Field(default="http://127.0.0.1:8000", min_length=1)
    cors_allowed_origins: tuple[str, ...] = Field(
        default=("http://127.0.0.1:5173", "http://localhost:5173")
    )
    mongodb_uri: str = Field(default="mongodb://localhost:27017", min_length=1)
    mongodb_database: str = Field(
        default="hyperlocal_workforce",
        min_length=1,
    )
    mongodb_server_selection_timeout_ms: int = Field(
        default=3000,
        ge=500,
        le=60000,
    )

    @field_validator("api_prefix")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or cleaned == "/":
            return ""
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned.rstrip("/")

    @field_validator("mongodb_uri")
    @classmethod
    def validate_mongodb_uri(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
            cleaned = cleaned[1:-1].strip()
        if not (cleaned.startswith("mongodb://") or cleaned.startswith("mongodb+srv://")):
            raise ValueError("MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'.")
        return cleaned


def load_settings(
    env_file: Path | None = DEFAULT_ENV_FILE,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Build Settings where OS environment variables override .env defaults."""
    file_values = parse_env_file(env_file) if env_file is not None else {}
    env_source = os.environ if environ is None else environ
    merged: dict[str, str] = {**file_values, **dict(env_source)}

    def _pick(key: str, default: object) -> object:
        raw = merged.get(key)
        if raw is None or raw.strip() == "":
            return default
        return raw.strip()

    db_name_fallback = _pick("MONGODB_DB_NAME", "hyperlocal_workforce")
    raw_cors = _pick("CORS_ALLOWED_ORIGINS", "")
    cors_origins = (
        tuple(origin.strip().rstrip("/") for origin in str(raw_cors).split(",") if origin.strip())
        if str(raw_cors).strip()
        else ("http://127.0.0.1:5173", "http://localhost:5173")
    )
    return Settings(
        app_name=str(_pick("APP_NAME", "Intelligent Hyperlocal Workforce Allocation API")),
        app_version=str(_pick("APP_VERSION", "0.1.0")),
        app_env=str(_pick("APP_ENV", "development")),  # type: ignore[arg-type]
        debug=str(_pick("DEBUG", "false")).lower() in {"1", "true", "yes", "on"},
        api_prefix=str(_pick("API_PREFIX", "/api/v1")),
        host=str(_pick("HOST", "127.0.0.1")),
        port=int(_pick("PORT", 8001)),
        ml_service_base_url=str(_pick("ML_SERVICE_BASE_URL", "http://127.0.0.1:8000")),
        cors_allowed_origins=cors_origins,
        mongodb_uri=str(_pick("MONGODB_URI", "mongodb://localhost:27017")),
        mongodb_database=str(_pick("MONGODB_DATABASE", db_name_fallback)),
        mongodb_server_selection_timeout_ms=int(
            _pick("MONGODB_SERVER_SELECTION_TIMEOUT_MS", 3000)
        ),
    )


@lru_cache(maxsize=1)
def get_cached_settings() -> Settings:
    """Return cached backend Settings instance for FastAPI dependency injection."""
    return load_settings()
