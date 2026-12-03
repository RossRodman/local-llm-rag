"""Keeps the index in step with the documents folder.

A sync compares the folder with what is indexed: new and changed PDFs are read,
split into passages and embedded; deleted ones are removed. A file whose size
and modification time match the index is not even opened, and one that was
only touched (same SHA-256) is not indexed again.
"""

import asyncio
import contextlib
import hashlib
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

from app import documents
from app.documents import FileFacts
from app.ingest.chunking import chunk_pages
from app.ingest.embeddings import passage_prefix
from app.ingest.pdf import ExtractedPdf, PdfError, read_pdf
from app.ollama import OllamaError

log = logging.getLogger(__name__)

# Bump when reading or chunking changes in a way that should re-index every file.
PIPELINE_VERSION = 1

_SYNC_LOCK_ID = 7_310_442_020


class Embedder(Protocol):
    async def embed(self, model: str, inputs: list[str]) -> list[list[float]]: ...


class Progress(BaseModel):
    file: str
    files_done: int
    files_total: int
    chunks_done: int
    chunks_total: int


class SyncReport(BaseModel):
    started_at: datetime
    finished_at: datetime
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    failed: int = 0
    # Why the sync stopped early (Ollama down, model missing, folder missing).
    error: str | None = None


class IndexerState(BaseModel):
    running: bool
    progress: Progress | None
    last_sync: SyncReport | None
    watch_interval: int


@dataclass(frozen=True)
class _FoundFile:
    path: str  # relative, with forward slashes
    absolute: Path
    size_bytes: int
    mtime_ns: int


class SyncAborted(Exception):
    """Something outside the files went wrong; the next sync tries again."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def scan_folder(folder: Path) -> list[_FoundFile]:
    """Every PDF under the folder, hidden files and folders left out."""
    if not folder.is_dir():
        raise SyncAborted(f"The documents folder does not exist: {folder}")

    found: list[_FoundFile] = []
    for root, dirs, files in os.walk(folder, followlinks=True):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if name.startswith(".") or not name.lower().endswith(".pdf"):
                continue
            absolute = Path(root) / name
            try:
                stat = absolute.stat()
            except OSError:
                continue  # removed or unreadable since os.walk listed it
            found.append(
                _FoundFile(
                    path=absolute.relative_to(folder).as_posix(),
                    absolute=absolute,
                    size_bytes=stat.st_size,
                    mtime_ns=stat.st_mtime_ns,
                )
            )
    return found


class Indexer:
    def __init__(
        self,
        pool: AsyncConnectionPool,
        embedder: Embedder,
        *,
        documents_dir: Path,
        embed_model: str,
        chunk_size: int,
        chunk_overlap: int,
        batch_size: int = 16,
        watch_interval: int = 0,
        read: Callable[[Path], ExtractedPdf] = read_pdf,
    ) -> None:
        self._pool = pool
        self._embedder = embedder
        self._folder = documents_dir
        self._model = embed_model
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._batch_size = batch_size
        self._watch_interval = watch_interval
        self._read = read

        self._lock = asyncio.Lock()
        self._wake = asyncio.Event()
        self._progress: Progress | None = None
        self._last_sync: SyncReport | None = None

    @property
    def index_version(self) -> str:
        """Passages made under other settings are not comparable: those files are re-indexed."""
        return f"{self._model}|chunks {self._chunk_size}/{self._chunk_overlap}|v{PIPELINE_VERSION}"

    def state(self) -> IndexerState:
        return IndexerState(
            running=self._lock.locked(),
            progress=self._progress,
            last_sync=self._last_sync,
            watch_interval=self._watch_interval,
        )

    def request_sync(self) -> None:
        """Ask the watch loop to sync now (or right after the sync that is running)."""
        self._wake.set()

    async def watch(self) -> None:
        """Sync at startup, then every `watch_interval` seconds and whenever asked."""
        while True:
            self._wake.clear()
            await self.sync()
            timeout = self._watch_interval or None
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout)

    async def sync(self) -> SyncReport:
        async with self._lock:
            report = SyncReport(started_at=_now(), finished_at=_now())
            started = time.monotonic()
            try:
                await self._sync(report)
            except (SyncAborted, OllamaError) as error:
                report.error = str(error)
                log.warning("Sync stopped: %s", error)
            except Exception:
                report.error = "Unexpected error; see the server log"
                log.exception("Sync failed")
            finally:
                self._progress = None
                report.finished_at = _now()
                self._last_sync = report

            if report.added or report.updated or report.removed or report.failed:
                log.info(
                    "Sync done in %.1fs: %d added, %d updated, %d removed, %d failed",
                    time.monotonic() - started,
                    report.added,
                    report.updated,
                    report.removed,
                    report.failed,
                )
            return report

    async def _sync(self, report: SyncReport) -> None:
        # One indexer at a time across processes: the server's watcher and
        # `python -m app.ingest` would otherwise rewrite the same passages.
        async with self._pool.connection() as lock:
            cursor = await lock.execute("SELECT pg_try_advisory_lock(%s)", (_SYNC_LOCK_ID,))
            row = await cursor.fetchone()
            if not (row and row[0]):
                raise SyncAborted("Another indexer is working on the folder; try again shortly")
            try:
                await self._sync_folder(report)
            finally:
                await lock.execute("SELECT pg_advisory_unlock(%s)", (_SYNC_LOCK_ID,))

    async def _sync_folder(self, report: SyncReport) -> None:
        found = await asyncio.to_thread(scan_folder, self._folder)
        known = await documents.known_files(self._pool)
        version = self.index_version

        gone = sorted(set(known) - {file.path for file in found})
        if gone:
            await documents.delete_documents(self._pool, gone)
            report.removed = len(gone)
            log.info("Removed from the index: %s", ", ".join(gone))

        todo: list[tuple[_FoundFile, str, bool]] = []
        for file in found:
            entry = known.get(file.path)
            same_version = entry is not None and entry.index_version == version
            if (
                entry is not None
                and same_version
                and (entry.size_bytes, entry.mtime_ns) == (file.size_bytes, file.mtime_ns)
            ):
                report.unchanged += 1
                continue
            try:
                sha256 = await asyncio.to_thread(sha256_of, file.absolute)
            except OSError:
                continue  # removed while we looked; the next sync sees it gone
            if entry is not None and same_version and entry.sha256 == sha256:
                await documents.touch(self._pool, entry.id, file.mtime_ns)
                report.unchanged += 1
                continue
            todo.append((file, sha256, entry is None))

        for done, (file, sha256, is_new) in enumerate(todo):
            facts = FileFacts(file.path, sha256, file.size_bytes, file.mtime_ns)
            self._progress = Progress(
                file=file.path,
                files_done=done,
                files_total=len(todo),
                chunks_done=0,
                chunks_total=0,
            )
            if await self._index(file, facts):
                if is_new:
                    report.added += 1
                else:
                    report.updated += 1
            else:
                report.failed += 1

    async def _index(self, file: _FoundFile, facts: FileFacts) -> bool:
        """Index one file; False when the file itself is the problem."""
        try:
            pdf = await asyncio.to_thread(self._read, file.absolute)
        except PdfError as error:
            log.warning("Can't index %s: %s", file.path, error)
            await documents.save_failed(
                self._pool, facts, error=str(error), index_version=self.index_version
            )
            return False
        except Exception as error:
            # pypdf has many ways to fail on a damaged file; none should stop the sync.
            log.exception("Can't read %s", file.path)
            await documents.save_failed(
                self._pool,
                facts,
                error=f"Could not read the PDF ({type(error).__name__})",
                index_version=self.index_version,
            )
            return False

        chunks = chunk_pages(pdf.pages, size=self._chunk_size, overlap=self._chunk_overlap)
        embeddings = await self._embed([chunk.text for chunk in chunks])
        await documents.save_indexed(
            self._pool,
            facts,
            title=pdf.title,
            pages=len(pdf.pages),
            index_version=self.index_version,
            chunks=chunks,
            embeddings=embeddings,
        )
        log.info("Indexed %s: %d pages, %d passages", file.path, len(pdf.pages), len(chunks))
        return True

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        prefix = passage_prefix(self._model)
        embeddings: list[list[float]] = []
        if self._progress:
            self._progress = self._progress.model_copy(update={"chunks_total": len(texts)})
        for start in range(0, len(texts), self._batch_size):
            batch = [prefix + text for text in texts[start : start + self._batch_size]]
            embeddings.extend(await self._embedder.embed(self._model, batch))
            if self._progress:
                self._progress = self._progress.model_copy(update={"chunks_done": len(embeddings)})
        return embeddings


def _now() -> datetime:
    return datetime.now(UTC)
