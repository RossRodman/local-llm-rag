import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import DatabaseInfo
from app.main import create_app
from app.ollama import OllamaError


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
    return url
