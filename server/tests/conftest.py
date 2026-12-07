import hashlib
import os
from collections.abc import AsyncGenerator, AsyncIterator, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict

from app.config import Settings
from app.db import Database, DatabaseInfo
from app.main import create_app
from app.ollama import ChatChunk, ChatMessage, ChatStats, ModelInfo, OllamaError, model_ref


@dataclass
class FakeDatabase:
    info_result: DatabaseInfo | Exception = field(
        default_factory=lambda: DatabaseInfo(postgres="17.6", pgvector="0.8.1")
    )

    async def info(self) -> DatabaseInfo:
        if isinstance(self.info_result, Exception):
            raise self.info_result
        return self.info_result


@dataclass
class FakeOllama:
    models: set[str] = field(default_factory=lambda: {"llama3.2:3b", "nomic-embed-text:latest"})
    up: bool = True

    async def version(self) -> str:
        if not self.up:
            raise OllamaError("Ollama is unreachable")
        return "0.13.0"

    async def installed_models(self) -> set[str]:
        if not self.up:
            raise OllamaError("Ollama is unreachable")
        return self.models

    async def list_models(self) -> list[ModelInfo]:
        if not self.up:
            raise OllamaError("Ollama is unreachable")
        return [
            ModelInfo(
                name=model_ref(name),
                family=None,
                parameter_size="3B",
                quantization="Q4_K_M",
                size_bytes=2_000_000_000,
                capabilities=frozenset({"embedding" if "embed" in name else "completion"}),
            )
            for name in sorted(self.models)
        ]


def make_settings(**overrides: Any) -> Settings:
    # _env_file=None: tests never read a developer's .env.
    return Settings(_env_file=None, **overrides)


@pytest.fixture
def db() -> FakeDatabase:
    return FakeDatabase()


@pytest.fixture
def ollama() -> FakeOllama:
    return FakeOllama()


@pytest.fixture
def client(db: FakeDatabase, ollama: FakeOllama) -> Iterator[TestClient]:
    app = create_app(make_settings(), db=db, ollama=ollama)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def database_url() -> str:
    """A real Postgres with pgvector, for the integration tests."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    # The tests empty the tables: never point them at a database that matters.
    name = conninfo_to_dict(url).get("dbname")
    if not str(name).endswith("_test"):
        pytest.fail(f"TEST_DATABASE_URL must name a database ending in _test, not {name!r}")
    # Fail fast instead of hanging when nothing (or the wrong thing) answers.
    return url + ("&" if "?" in url else "?") + "connect_timeout=5"


@pytest.fixture
async def pg(database_url: str) -> AsyncIterator[Database]:
    """An open, migrated database with no documents in it."""
    database = Database(database_url, max_size=4)
    await database.open()
    async with database.pool.connection() as conn:
        await conn.execute("TRUNCATE documents RESTART IDENTITY CASCADE")
    try:
        yield database
    finally:
        await database.close()


class FakeEmbedder:
    """Deterministic 8-dimensional vectors; records what it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self.error: Exception | None = None

    @property
    def texts(self) -> list[str]:
        return [text for _, batch in self.calls for text in batch]

    async def embed(self, model: str, inputs: list[str]) -> list[list[float]]:
        if self.error:
            raise self.error
        self.calls.append((model, inputs))
        return [
            [byte / 255 for byte in hashlib.sha256(text.encode()).digest()[:8]] for text in inputs
        ]


class FakeChat(FakeEmbedder):
    """Embeds like FakeEmbedder and answers with `reply`, a few characters at a time."""

    def __init__(self, reply: str = "Lunch is from noon to one [1].") -> None:
        super().__init__()
        self.reply = reply
        self.chat_error: Exception | None = None
        self.chats: list[list[ChatMessage]] = []
        self.chat_models: list[str] = []
        self.max_tokens: list[int] = []
        self.cut_off = False

    async def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        context_tokens: int,
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[ChatChunk]:
        self.chats.append(list(messages))
        self.chat_models.append(model)
        self.max_tokens.append(max_tokens)
        for start in range(0, len(self.reply), 5):
            yield ChatChunk(self.reply[start : start + 5])
            if self.chat_error:
                raise self.chat_error
        yield ChatChunk(
            "",
            ChatStats(
                prompt_tokens=100,
                answer_tokens=10,
                prompt_seconds=1.0,
                answer_seconds=0.5,
                load_seconds=0.0,
                cut_off=self.cut_off,
            ),
        )
