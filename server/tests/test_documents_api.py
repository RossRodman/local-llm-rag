from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database
from app.main import create_app
from tests.conftest import FakeEmbedder, FakeOllama, make_settings
from tests.pdfs import write_pdf

pytestmark = pytest.mark.integration

PAGE = " ".join(f"Rule {n}: lunch is from noon to one." for n in range(30))


class EmbeddingOllama(FakeOllama, FakeEmbedder):
    def __init__(self) -> None:
        FakeOllama.__init__(self)
        FakeEmbedder.__init__(self)


@pytest.fixture
async def app(pg: Database, tmp_path: Path) -> AsyncIterator[FastAPI]:
    write_pdf(tmp_path / "rules.pdf", [PAGE, PAGE], title="House rules")
    write_pdf(tmp_path / "scan.pdf", [""])
    application = create_app(
        make_settings(documents_dir=tmp_path, chunk_size=300, chunk_overlap=60),
        db=pg,
        ollama=EmbeddingOllama(),
        watch=False,
    )
    async with application.router.lifespan_context(application):
        await application.state.indexer.sync()
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_lists_documents_and_the_indexer(client: httpx.AsyncClient) -> None:
    body = (await client.get("/api/documents")).json()

    rules, scan = body["documents"]
    assert rules["path"] == "rules.pdf"
    assert rules["title"] == "House rules"
    assert rules["pages"] == 2
    assert rules["status"] == "indexed"
    assert rules["chunk_count"] > 2
    assert scan["status"] == "failed"
    assert "scanned PDF" in scan["error"]

    indexer = body["indexer"]
    assert indexer["running"] is False
    assert indexer["progress"] is None
    assert indexer["last_sync"]["added"] == 1
    assert indexer["last_sync"]["failed"] == 1


async def test_document_and_its_passages(client: httpx.AsyncClient) -> None:
    document = (await client.get("/api/documents/1")).json()
    assert document["sha256"]
    assert document["index_version"].startswith("nomic-embed-text|chunks 300/60")

    first = (await client.get("/api/documents/1/passages?limit=2")).json()
    rest = (await client.get("/api/documents/1/passages?offset=2&limit=200")).json()

    assert first["total"] == rest["total"] == document["chunk_count"]
    assert [p["ordinal"] for p in first["passages"]] == [0, 1]
    assert len(first["passages"]) + len(rest["passages"]) == document["chunk_count"]
    assert first["passages"][0]["page_start"] == 1
    assert first["passages"][0]["text"].startswith("Rule 0: lunch is from noon to one.")
    assert rest["passages"][-1]["page_end"] == 2


async def test_the_pdf_opens_in_the_browser(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/documents/1/file")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.content.startswith(b"%PDF-")


async def test_file_gone_from_the_folder(client: httpx.AsyncClient, tmp_path: Path) -> None:
    (tmp_path / "rules.pdf").unlink()

    response = await client.get("/api/documents/1/file")

    assert response.status_code == 404
    assert response.json() == {"detail": "The file is no longer in the folder"}


@pytest.mark.parametrize(
    "url", ["/api/documents/99", "/api/documents/99/passages", "/api/documents/99/file"]
)
async def test_unknown_document(client: httpx.AsyncClient, url: str) -> None:
    response = await client.get(url)

    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found"}


async def test_bad_paging(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/documents/1/passages?limit=0")).status_code == 422
    assert (await client.get("/api/documents/1/passages?offset=-1")).status_code == 422


async def test_scan_now(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/documents/sync")

    assert response.status_code == 202
    assert response.json()["watch_interval"] == 30
