"""The FastAPI app.

uvicorn app.main:create_app --factory
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.answers import Answerer
from app.config import Settings, get_settings
from app.db import Database
from app.ingest.indexer import Indexer
from app.ollama import Ollama
from app.routes import ask, documents, health, models, status
from app.status import DatabaseProbe, OllamaProbe

log = logging.getLogger("app")


class _SkipHealthChecks(logging.Filter):
    """Docker asks /health every 10 seconds; those requests don't belong in the log."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        return not (isinstance(args, tuple) and len(args) >= 3 and args[2] == "/health")


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    # One line per Ollama request is noise at info level.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").addFilter(_SkipHealthChecks())


def create_app(
    settings: Settings | None = None,
    *,
    db: DatabaseProbe | None = None,
    ollama: OllamaProbe | None = None,
    watch: bool = True,
) -> FastAPI:
    """Build the app.

    Without `db` and `ollama` they are made from the settings, and the database is
    connected and migrated at startup. Tests pass their own, already open. With a
    real `Database`, questions are answered, and the indexer watches the documents
    folder unless `watch` is off.
    """
    settings = settings or get_settings()
    _configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        own_db = Database(settings.database_url) if db is None else None
        own_ollama = Ollama(settings.ollama_url) if ollama is None else None
        try:
            if own_db:
                await own_db.open()
                log.info("Connected to Postgres, schema up to date")
            app.state.db = db or own_db
            app.state.ollama = ollama or own_ollama

            watcher: asyncio.Task[None] | None = None
            if isinstance(app.state.db, Database):
                app.state.indexer = Indexer(
                    app.state.db.pool,
                    app.state.ollama,
                    documents_dir=settings.documents_dir,
                    embed_model=settings.embed_model,
                    chunk_size=settings.chunk_size,
                    chunk_overlap=settings.chunk_overlap,
                    batch_size=settings.embed_batch_size,
                    watch_interval=settings.watch_interval,
                )
                app.state.answerer = Answerer(
                    app.state.db.pool,
                    app.state.ollama,
                    chat_model=settings.chat_model,
                    embed_model=settings.embed_model,
                    index_version=app.state.indexer.index_version,
                    passages=settings.answer_passages,
                    context_tokens=settings.chat_context,
                    temperature=settings.chat_temperature,
                    answer_tokens=settings.answer_tokens,
                )
                if watch:
                    watcher = asyncio.create_task(app.state.indexer.watch(), name="indexer")
            try:
                yield
            finally:
                if watcher:
                    watcher.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await watcher
        finally:
            if own_db:
                await own_db.close()
            if own_ollama:
                await own_ollama.aclose()

    app = FastAPI(
        title="Local LLM RAG",
        summary="Ask a folder of PDFs, answered by a local LLM with the sources cited.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(health.router)
    app.include_router(status.router)
    app.include_router(documents.router)
    app.include_router(ask.router)
    app.include_router(models.router)
    return app
