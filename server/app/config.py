"""Settings, read from the environment and from .env (in the repo root or in server/)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Postgres with the pgvector extension.
    database_url: str = "postgresql://rag:rag@localhost:55432/rag"

    # The Ollama server and the two models it runs: one answers, one embeds.
    ollama_url: str = "http://localhost:11434"
    chat_model: str = Field(default="llama3.2:3b", min_length=1)
    embed_model: str = Field(default="nomic-embed-text", min_length=1)

    # The folder of PDFs to answer from, and how often it is checked for
    # new, changed and deleted files (seconds; 0 turns the watcher off).
    documents_dir: Path = Path("../documents")
    watch_interval: int = Field(default=30, ge=0)

    # Passages: about this many characters, each repeating the end of the one
    # before, so a sentence cut at a boundary is whole in one of them.
    chunk_size: int = Field(default=1200, ge=200, le=8000)
    chunk_overlap: int = Field(default=200, ge=0)
    # Passages sent to the embedding model per request.
    embed_batch_size: int = Field(default=16, ge=1, le=256)

    # Answers: how many passages the chat model reads for each question, the
    # size of its context window in tokens (the passages, the question and the
    # answer must fit), and how freely it words the answer (0 = always the same).
    answer_passages: int = Field(default=6, ge=1, le=20)
    chat_context: int = Field(default=8192, ge=2048, le=131072)
    chat_temperature: float = Field(default=0.1, ge=0, le=2)
    # The longest answer, in tokens: a model that repeats itself is stopped there.
    answer_tokens: int = Field(default=1024, ge=64, le=8192)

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

    @model_validator(mode="after")
    def _overlap_fits(self) -> "Settings":
        if self.chunk_overlap * 2 > self.chunk_size:
            raise ValueError("chunk_overlap must be at most half of chunk_size")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
