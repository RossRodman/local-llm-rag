"""What the stack is made of and whether each part is ready."""

import asyncio
import logging
from typing import Literal, Protocol

from pydantic import BaseModel

from app.db import DatabaseInfo
from app.ollama import model_ref

log = logging.getLogger(__name__)

CHECK_TIMEOUT = 5.0


class DatabaseProbe(Protocol):
    async def info(self) -> DatabaseInfo: ...


class OllamaProbe(Protocol):
    async def version(self) -> str: ...
    async def installed_models(self) -> set[str]: ...


class Component(BaseModel):
    name: Literal["database", "ollama"]
    ok: bool
    version: str | None = None
    error: str | None = None


class Model(BaseModel):
    role: Literal["chat", "embeddings"]
    name: str
    # None when Ollama can't be asked.
    installed: bool | None


class Status(BaseModel):
    status: Literal["ok", "degraded"]
    components: list[Component]
    models: list[Model]


async def check_database(db: DatabaseProbe) -> Component:
    try:
        info = await asyncio.wait_for(db.info(), CHECK_TIMEOUT)
    except Exception as error:
        log.warning("Database check failed: %s", error)
        return Component(name="database", ok=False, error="Postgres is unreachable")

    if info.pgvector is None:
        return Component(
            name="database",
            ok=False,
            version=f"PostgreSQL {info.postgres}",
            error="The pgvector extension is not installed",
        )
    return Component(
        name="database", ok=True, version=f"PostgreSQL {info.postgres}, pgvector {info.pgvector}"
    )


async def check_ollama(ollama: OllamaProbe) -> tuple[Component, set[str] | None]:
    try:
        version, installed = await asyncio.wait_for(
            asyncio.gather(ollama.version(), ollama.installed_models()), CHECK_TIMEOUT
        )
    except Exception as error:
        log.warning("Ollama check failed: %s", error)
        return Component(name="ollama", ok=False, error="Ollama is unreachable"), None
    return Component(name="ollama", ok=True, version=f"Ollama {version}"), installed


async def collect_status(
    db: DatabaseProbe, ollama: OllamaProbe, *, chat_model: str, embed_model: str
) -> Status:
    database, (llm, installed) = await asyncio.gather(check_database(db), check_ollama(ollama))
    models = [
        Model(
            role=role,
            name=name,
            installed=None if installed is None else model_ref(name) in installed,
        )
        for role, name in (("chat", chat_model), ("embeddings", embed_model))
    ]
    ready = database.ok and llm.ok and all(model.installed for model in models)
    return Status(status="ok" if ready else "degraded", components=[database, llm], models=models)
