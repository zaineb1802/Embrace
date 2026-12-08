"""Environment-based configuration.

Values come from environment variables, then `<repo>/.env`, then `backend/.env`
(the legacy location, still honoured so an existing GEMINI_API_KEY keeps working).
"""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- runtime ---
    env: str = Field("development", alias="APP_ENV")  # development | test | production
    log_level: str = "INFO"
    log_json: bool = True
    log_file: str = ""  # e.g. logs/server.log (relative to where the server is started)
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'embrace.db').as_posix()}"
    allowed_origins: str = "http://localhost:5173,http://localhost:4173"

    # --- auth ---
    jwt_secret: str = ""
    caregiver_token_hours: int = 12
    child_token_days: int = 90
    password_iterations: int = 390_000
    admin_emails: str = ""  # comma-separated caregiver emails allowed to review the knowledge base

    # --- limits ---
    max_body_bytes: int = 64 * 1024
    max_message_chars: int = 500
    rate_limit_auth_per_min: int = 10
    rate_limit_chat_per_min: int = 30
    rate_limit_default_per_min: int = 120

    # --- LLM providers (ordered fallback chain) ---
    llm_providers: str = "groq,gemini,openrouter,openai_compat"  # fastest first; missing keys are skipped
    llm_timeout_seconds: float = 25.0
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemma-4-31b-it:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openai_compat_api_key: str = ""
    openai_compat_model: str = ""
    openai_compat_base_url: str = ""

    # --- safety ---
    safety_llm_check: bool = True  # structured LLM safety check when a provider is available
    safety_llm_timeout_seconds: float = 8.0
    safety_store_excerpt: bool = True  # store a redacted, truncated excerpt with alerts
    default_emergency_number: str = "112"

    # --- embeddings / RAG ---
    embedding_provider: str = "local"  # local | gemini
    embedding_dim: int = 256
    rag_top_k: int = 3
    memory_top_k: int = 4
    rag_min_score: float = 0.08

    # --- notifications ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    webhook_timeout_seconds: float = 5.0

    @field_validator("env")
    @classmethod
    def _env(cls, v: str) -> str:
        v = v.lower().strip()
        if v not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        return v

    @property
    def origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def provider_chain(self) -> List[str]:
        return [p.strip().lower() for p in self.llm_providers.split(",") if p.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def twilio_configured(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.twilio_from_number)


_EPHEMERAL_SECRET = secrets.token_urlsafe(48)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.jwt_secret:
        if s.env == "production":
            raise RuntimeError("JWT_SECRET must be set (32+ characters) when APP_ENV=production")
        s.jwt_secret = _EPHEMERAL_SECRET  # dev/test only: tokens stop working after a restart
    elif s.env == "production" and len(s.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 characters in production")
    return s
