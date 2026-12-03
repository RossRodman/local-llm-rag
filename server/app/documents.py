"""Documents and their passages in Postgres."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from psycopg import AsyncConnection
from psycopg.rows import class_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

from app.ingest.chunking import Chunk


class Document(BaseModel):
    id: int
    path: str
    title: str | None
    pages: int
    chunk_count: int
    size_bytes: int
    status: Literal["indexed", "failed"]
    error: str | None
    indexed_at: datetime


class DocumentDetail(Document):
    sha256: str
    index_version: str


class Passage(BaseModel):
    ordinal: int
    page_start: int
    page_end: int
    text: str


@dataclass(frozen=True)
class KnownFile:
    """What the indexer needs to tell whether a file changed."""

    id: int
    path: str
    sha256: str
    size_bytes: int
    mtime_ns: int
    status: str
    index_version: str


@dataclass(frozen=True)
class FileFacts:
    path: str
    sha256: str
    size_bytes: int
    mtime_ns: int


_DOCUMENT_COLUMNS = "id, path, title, pages, chunk_count, size_bytes, status, error, indexed_at"


async def list_documents(pool: AsyncConnectionPool) -> list[Document]:
    async with pool.connection() as conn:
        cursor = conn.cursor(row_factory=class_row(Document))
        await cursor.execute(f"SELECT {_DOCUMENT_COLUMNS} FROM documents ORDER BY lower(path)")
        return await cursor.fetchall()


async def get_document(pool: AsyncConnectionPool, document_id: int) -> DocumentDetail | None:
    async with pool.connection() as conn:
        cursor = conn.cursor(row_factory=class_row(DocumentDetail))
        await cursor.execute(
            f"SELECT {_DOCUMENT_COLUMNS}, sha256, index_version FROM documents WHERE id = %s",
            (document_id,),
        )
        return await cursor.fetchone()


async def list_passages(
    pool: AsyncConnectionPool, document_id: int, *, offset: int, limit: int
) -> list[Passage]:
    async with pool.connection() as conn:
        cursor = conn.cursor(row_factory=class_row(Passage))
        await cursor.execute(
            "SELECT ordinal, page_start, page_end, text FROM chunks"
            " WHERE document_id = %s ORDER BY ordinal OFFSET %s LIMIT %s",
            (document_id, offset, limit),
        )
        return await cursor.fetchall()


async def known_files(pool: AsyncConnectionPool) -> dict[str, KnownFile]:
    async with pool.connection() as conn:
        cursor = conn.cursor(row_factory=class_row(KnownFile))
        await cursor.execute(
            "SELECT id, path, sha256, size_bytes, mtime_ns, status, index_version FROM documents"
        )
        return {row.path: row for row in await cursor.fetchall()}


async def touch(pool: AsyncConnectionPool, document_id: int, mtime_ns: int) -> None:
    """Same content, new modification time: remember it so the file isn't read again."""
    async with pool.connection() as conn:
        await conn.execute(
            "UPDATE documents SET mtime_ns = %s WHERE id = %s", (mtime_ns, document_id)
        )


async def delete_documents(pool: AsyncConnectionPool, paths: Sequence[str]) -> None:
    async with pool.connection() as conn:
        await conn.execute("DELETE FROM documents WHERE path = ANY(%s)", (list(paths),))


def vector_literal(embedding: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


async def save_indexed(
    pool: AsyncConnectionPool,
    facts: FileFacts,
    *,
    title: str | None,
    pages: int,
    index_version: str,
    chunks: Sequence[Chunk],
    embeddings: Sequence[Sequence[float]],
) -> int:
    """Replace the file's passages in one transaction: searches see the old or the new."""
    assert len(chunks) == len(embeddings)
    async with pool.connection() as conn, conn.transaction():
        document_id = await _upsert(
            conn,
            facts,
            title=title,
            pages=pages,
            status="indexed",
            error=None,
            index_version=index_version,
            chunk_count=len(chunks),
        )
        await conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        async with conn.cursor().copy(
            "COPY chunks (document_id, ordinal, page_start, page_end, text, embedding) FROM STDIN"
        ) as copy:
            for chunk, embedding in zip(chunks, embeddings, strict=True):
                await copy.write_row(
                    (
                        document_id,
                        chunk.ordinal,
                        chunk.page_start,
                        chunk.page_end,
                        chunk.text,
                        vector_literal(embedding),
                    )
                )
    return document_id


async def save_failed(
    pool: AsyncConnectionPool, facts: FileFacts, *, error: str, index_version: str
) -> int:
    """A file that can't be indexed is listed with the reason, and has no passages."""
    async with pool.connection() as conn, conn.transaction():
        document_id = await _upsert(
            conn,
            facts,
            title=None,
            pages=0,
            status="failed",
            error=error,
            index_version=index_version,
            chunk_count=0,
        )
        await conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
    return document_id


async def _upsert(
    conn: AsyncConnection,
    facts: FileFacts,
    *,
    title: str | None,
    pages: int,
    status: str,
    error: str | None,
    index_version: str,
    chunk_count: int,
) -> int:
    cursor = await conn.execute(
        """
        INSERT INTO documents (path, sha256, size_bytes, mtime_ns, title, pages, status, error,
                               index_version, chunk_count, indexed_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
        ON CONFLICT (path) DO UPDATE SET
            sha256 = EXCLUDED.sha256, size_bytes = EXCLUDED.size_bytes,
            mtime_ns = EXCLUDED.mtime_ns, title = EXCLUDED.title, pages = EXCLUDED.pages,
            status = EXCLUDED.status, error = EXCLUDED.error,
            index_version = EXCLUDED.index_version, chunk_count = EXCLUDED.chunk_count,
            indexed_at = now()
        RETURNING id
        """,
        (
            facts.path,
            facts.sha256,
            facts.size_bytes,
            facts.mtime_ns,
            title,
            pages,
            status,
            error,
            index_version,
            chunk_count,
        ),
    )
    row = await cursor.fetchone()
    assert row is not None
    return int(row[0])
