from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_JWT_SECRET = "dev-only-change-me-before-deploying-to-production"
BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "Career Platform API"
    api_prefix: str = "/api"

    database_url: str = "sqlite:///./career_platform.db"

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24
    jwt_remember_days: int = 30

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    )

    admin_emails: str = ""

    max_upload_mb: int = 8
    max_text_chars: int = 60000

    # Lightweight local similarity by default (no torch / sentence-transformers / ChromaDB)
    embedding_provider: str = "tfidf"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_store_provider: str = "memory"

    # Optional LLM hook (disabled by default)
    llm_provider: str = "disabled"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 45

    # OA Arena runner safety flag (keep false on public servers)
    enable_code_runner: bool = False
    code_runner_timeout_seconds: int = 3

    strong_match_threshold: float = 0.65
    partial_match_threshold: float = 0.35
    weak_match_threshold: float = 0.18

    score_weight_skills: float = 0.40
    score_weight_experience: float = 0.25
    score_weight_responsibilities: float = 0.20
    score_weight_education: float = 0.10
    score_weight_semantic: float = 0.05

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, value):
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                return json.loads(raw)
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def skill_kb_path(self) -> Path:
        return BASE_DIR / "data" / "skills.json"

    @property
    def oa_problems_path(self) -> Path:
        return BASE_DIR / "data" / "oa_problems.json"

    @property
    def roadmaps_path(self) -> Path:
        return BASE_DIR / "data" / "roadmaps.json"

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    def validate_production_secrets(self) -> None:
        if self.app_env.lower() == "production" and (
            not self.jwt_secret or self.jwt_secret == DEFAULT_JWT_SECRET or len(self.jwt_secret) < 24
        ):
            raise RuntimeError(
                "Refusing to start in production with the default or short JWT_SECRET. "
                "Set a strong random JWT_SECRET in your environment."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
