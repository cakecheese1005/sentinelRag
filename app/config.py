"""Application settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,  # a rejected secret must not appear in the startup error
    )

    # Secrets. SecretStr prints as '**********', so logging settings is harmless.
    # No default for the JWT key: the app must refuse to start without one.
    jwt_secret_key: SecretStr
    gemini_api_key: SecretStr = SecretStr("")

    # Authentication
    access_token_minutes: int = Field(default=30, gt=0)

    # Storage (SQLite file and ChromaDB folder live here)
    data_dir: Path = Path("data")

    # Comma-separated list, e.g. "http://localhost:3000,https://app.example.com"
    cors_origins: str = ""

    # Upload limits
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_pdf_pages: int = Field(default=300, gt=0)
    max_pdf_characters: int = Field(default=2_000_000, gt=0)

    # RAG. all-MiniLM-L6-v2 truncates input after 256 tokens (roughly 1000
    # English characters), so chunks are kept below that.
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = Field(default=800, gt=0)
    chunk_overlap: int = Field(default=120, ge=0)
    retrieval_top_k: int = Field(default=5, gt=0)
    min_relevance: float = Field(default=0.3, ge=0, le=1)

    # Gemini
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = Field(default=30, gt=0)

    # Rate limits, per minute
    auth_requests_per_minute: int = Field(default=10, gt=0)
    queries_per_minute: int = Field(default=20, gt=0)

    @field_validator("jwt_secret_key")
    @classmethod
    def require_strong_jwt_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
        return value

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_origin(cls, value: str) -> str:
        if "*" in value:
            raise ValueError("CORS_ORIGINS must list explicit origins, not '*'")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()