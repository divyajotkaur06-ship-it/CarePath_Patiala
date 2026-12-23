"""Application configuration loaded from environment variables (and an optional .env file)."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEV_SECRET_FILE = BACKEND_DIR / ".dev_jwt_secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"

    # Database: file-based SQLite by default; point at PostgreSQL in production,
    # e.g. postgresql+psycopg://user:pass@host:5432/carepath
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'carepath.db').as_posix()}"

    # Auth
    jwt_secret: str | None = Field(default=None, repr=False)
    jwt_algorithm: str = "HS256"
    access_token_expiry_minutes: int = Field(default=60, ge=5, le=24 * 60)

    # Hospital directory source (read-only). If this path does not exist the importer
    # searches <project>/data and <project> for a workbook with a "Hospital Name" header.
    hospital_dataset_path: Path = PROJECT_ROOT / "Patiala_Hospitals_Verified.xlsx"

    # Local timezone used to decide the "appointment day" for check-in and queues
    app_timezone: str = "Asia/Kolkata"

    # CORS origins for the Vite dev server
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Optional LLM adapter for guidance (never required)
    guidance_llm_provider: Literal["none", "ollama"] = "none"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1"
    guidance_llm_timeout_seconds: float = 8.0

    log_level: str = "INFO"

    # When true, every slot created is labelled as development/demo availability in the
    # UI, so demo data is never presented as published by the real hospital.
    # Defaults to on outside production.
    demo_mode: bool | None = None

    @model_validator(mode="after")
    def _check_secret(self) -> "Settings":
        if self.environment == "production":
            if not self.jwt_secret or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be set (>= 32 characters) in production")
        if self.demo_mode is None:
            self.demo_mode = self.environment != "production"
        return self

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def resolved_jwt_secret(self) -> str:
        """Return the signing key.

        Production requires JWT_SECRET. For local development only, a random key is
        generated once and stored in backend/.dev_jwt_secret (git-ignored) so tokens
        survive server reloads. No key is ever hard-coded.
        """
        if self.jwt_secret:
            return self.jwt_secret
        if self.environment == "production":  # pragma: no cover - guarded by validator
            raise RuntimeError("JWT_SECRET missing")
        if DEV_SECRET_FILE.exists():
            value = DEV_SECRET_FILE.read_text(encoding="utf-8").strip()
            if value:
                return value
        value = secrets.token_urlsafe(48)
        DEV_SECRET_FILE.write_text(value, encoding="utf-8")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
