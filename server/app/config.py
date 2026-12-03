"""Settings, read from the environment and from .env (in the repo root or in server/)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Postgres with the pgvector extension.
    database_url: str = "postgresql://rag:rag@localhost:5433/rag"

    # The Ollama server and the two models it runs: one answers, one embeds.
    ollama_url: str = "http://localhost:11434"
    chat_model: str = Field(default="llama3.2:3b", min_length=1)
    embed_model: str = Field(default="nomic-embed-text", min_length=1)

    # The folder of PDFs to answer from.
    documents_dir: Path = Path("../documents")

    log_level: Literal["debug", "info", "warning", "error"] = "info"

    @field_validator("database_url")
    @classmethod
    def _postgres_url(cls, value: str) -> str:
        if not value.startswith(("postgresql://", "postgres://")):
            raise ValueError("must be a postgresql:// URL")
        return value

    @field_validator("ollama_url")
    @classmethod
    def _http_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("must be an http:// or https:// URL")
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
