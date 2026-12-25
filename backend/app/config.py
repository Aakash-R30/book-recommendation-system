"""Environment-based application configuration for BookVerse backend."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def normalize_database_url(raw_url: str) -> str:
    """Normalize Postgres scheme strings for SQLAlchemy + psycopg3 compatibility."""
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://") and "+psycopg" not in raw_url:
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


class Settings:
    """Central runtime configuration loaded from environment variables."""

    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    _raw_secret = os.getenv("SECRET_KEY", "").strip()
    SECRET_KEY: str = (
        _raw_secret
        if _raw_secret and not _raw_secret.startswith("replace-with-")
        else secrets.token_urlsafe(32)
    )
    JWT_EXPIRES_HOURS: int = int(os.getenv("JWT_EXPIRES_HOURS", "72"))

    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data"))).resolve()
    PROCESSED_DIR: Path = Path(
        os.getenv("PROCESSED_DIR", str(DATA_DIR / "processed"))
    ).resolve()
    MODELS_DIR: Path = Path(
        os.getenv("MODELS_DIR", str(PROJECT_ROOT / "models"))
    ).resolve()
    CATALOG_DB_PATH: Path = Path(
        os.getenv("CATALOG_DB_PATH", str(PROCESSED_DIR / "catalog.db"))
    ).resolve()

    _default_db = f"sqlite:///{(DATA_DIR / 'bookverse_app.db').as_posix()}"
    DATABASE_URL: str = normalize_database_url(os.getenv("DATABASE_URL", _default_db))

    _raw_cors = os.getenv("CORS_ORIGINS", "*").strip()
    CORS_ORIGINS: list[str] | str = (
        "*"
        if _raw_cors == "*"
        else [origin.strip() for origin in _raw_cors.split(",") if origin.strip()]
    )


settings = Settings()
