import os
from pathlib import Path

import pytest

from app.db import Database
from app.ingest.indexer import Indexer, SyncAborted, scan_folder
from app.ollama import OllamaError
from tests.conftest import FakeEmbedder
from tests.pdfs import write_pdf

LONG_PAGE = " ".join(f"Sentence {n} talks about vacation policy." for n in range(40))


def make_indexer(db: Database, embedder: FakeEmbedder, folder: Path, **kwargs: int) -> Indexer:
    options = {"chunk_size": 400, "chunk_overlap": 80, "batch_size": 4, **kwargs}
    return Indexer(
        db.pool,
        embedder,
        documents_dir=folder,
        embed_model="nomic-embed-text",
        **options,  # type: ignore[arg-type]
    )


async def rows(db: Database, sql: str) -> list[tuple[object, ...]]:
    async with db.pool.connection() as conn:
        cursor = await conn.execute(sql.encode())
        return await cursor.fetchall()


def test_scan_finds_pdfs_in_subfolders(tmp_path: Path) -> None:
    write_pdf(tmp_path / "a.pdf", ["A."])
    write_pdf(tmp_path / "policies" / "B.PDF", ["B."])
    write_pdf(tmp_path / ".hidden" / "c.pdf", ["C."])
    write_pdf(tmp_path / ".d.pdf", ["D."])
    (tmp_path / "notes.txt").write_text("not a pdf")

    assert [file.path for file in scan_folder(tmp_path)] == ["a.pdf", "policies/B.PDF"]


def test_scan_needs_the_folder(tmp_path: Path) -> None:
    with pytest.raises(SyncAborted, match="does not exist"):
        scan_folder(tmp_path / "missing")


@pytest.mark.integration
async def test_first_sync_indexes_every_pdf(pg: Database, tmp_path: Path) -> None:
    write_pdf(tmp_path / "handbook.pdf", [LONG_PAGE, LONG_PAGE], title="Handbook")
    write_pdf(tmp_path / "faq" / "short.pdf", ["Is parking free? Yes."])
    write_pdf(tmp_path / "scan.pdf", ["", ""])
    embedder = FakeEmbedder()

    report = await make_indexer(pg, embedder, tmp_path).sync()

    assert (report.added, report.updated, report.failed, report.error) == (2, 0, 1, None)
    documents = await rows(
        pg, "SELECT path, title, pages, status, error, chunk_count FROM documents ORDER BY path"
    )
    assert documents[0][:2] == ("faq/short.pdf", None)
    assert documents[0][2:4] == (1, "indexed")
    assert documents[1][:4] == ("handbook.pdf", "Handbook", 2, "indexed")
    assert documents[2][:4] == ("scan.pdf", None, 0, "failed")
    assert "scanned PDF" in str(documents[2][4])

    passages = await rows(
        pg,
        "SELECT d.path, c.ordinal, c.page_start, c.page_end, vector_dims(c.embedding)"
        " FROM chunks c JOIN documents d ON d.id = c.document_id ORDER BY d.path, c.ordinal",
    )
    handbook = [p for p in passages if p[0] == "handbook.pdf"]
    assert documents[1][5] == len(handbook) > 4
    assert [p[1] for p in handbook] == list(range(len(handbook)))
    assert handbook[0][2] == 1
    assert handbook[-1][3] == 2
    assert {p[4] for p in passages} == {8}
    # nomic-embed-text is told these are documents, not questions.
    assert all(text.startswith("search_document: ") for text in embedder.texts)
    assert all(len(batch) <= 4 for _, batch in embedder.calls)


@pytest.mark.integration
async def test_unchanged_files_are_not_read_again(pg: Database, tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "a.pdf", ["Same content."])
    embedder = FakeEmbedder()
    indexer = make_indexer(pg, embedder, tmp_path)
    await indexer.sync()
    calls = len(embedder.calls)

    second = await indexer.sync()
    # Touched, but the content is the same.
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 5_000_000_000))
    third = await indexer.sync()

    assert (second.unchanged, second.added, second.updated) == (1, 0, 0)
    assert (third.unchanged, third.added, third.updated) == (1, 0, 0)
    assert len(embedder.calls) == calls


@pytest.mark.integration
async def test_changed_file_replaces_its_passages(pg: Database, tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "a.pdf", ["The office opens at 9."])
    indexer = make_indexer(pg, FakeEmbedder(), tmp_path)
    await indexer.sync()

    write_pdf(path, ["The office opens at 8.", "And closes at 6."])
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 5_000_000_000))
    report = await indexer.sync()

    assert (report.updated, report.added) == (1, 0)
    assert await rows(pg, "SELECT text FROM chunks") == [
        ("The office opens at 8. And closes at 6.",)
    ]
    assert await rows(pg, "SELECT id, pages FROM documents") == [(1, 2)]


@pytest.mark.integration
async def test_deleted_file_leaves_the_index(pg: Database, tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "a.pdf", ["Gone soon."])
    write_pdf(tmp_path / "b.pdf", ["Stays."])
    indexer = make_indexer(pg, FakeEmbedder(), tmp_path)
    await indexer.sync()

    path.unlink()
    report = await indexer.sync()

    assert (report.removed, report.unchanged) == (1, 1)
    assert await rows(pg, "SELECT path FROM documents") == [("b.pdf",)]
    assert await rows(pg, "SELECT text FROM chunks") == [("Stays.",)]


@pytest.mark.integration
async def test_new_settings_index_everything_again(pg: Database, tmp_path: Path) -> None:
    write_pdf(tmp_path / "a.pdf", [LONG_PAGE])
    await make_indexer(pg, FakeEmbedder(), tmp_path).sync()
    before = await rows(pg, "SELECT count(*) FROM chunks")

    report = await make_indexer(pg, FakeEmbedder(), tmp_path, chunk_size=800).sync()

    assert report.updated == 1
    assert (await rows(pg, "SELECT count(*) FROM chunks"))[0] < before[0]
    assert (await rows(pg, "SELECT index_version FROM documents"))[0][0] == (
        "nomic-embed-text|chunks 800/80|v1"
    )


@pytest.mark.integration
async def test_ollama_down_stops_the_sync_without_blaming_files(
    pg: Database, tmp_path: Path
) -> None:
    write_pdf(tmp_path / "a.pdf", ["Text."])
    embedder = FakeEmbedder()
    embedder.error = OllamaError("Ollama: model 'nomic-embed-text' not found")
    indexer = make_indexer(pg, embedder, tmp_path)

    report = await indexer.sync()

    assert report.error == "Ollama: model 'nomic-embed-text' not found"
    assert (report.added, report.failed) == (0, 0)
    assert await rows(pg, "SELECT count(*) FROM documents") == [(0,)]
    assert indexer.state().last_sync == report

    # Once the model is there, the next sync picks the file up.
    embedder.error = None
    assert (await indexer.sync()).added == 1


@pytest.mark.integration
async def test_a_broken_file_does_not_stop_the_others(pg: Database, tmp_path: Path) -> None:
    (tmp_path / "broken.pdf").write_bytes(b"%PDF-1.4 truncated")
    write_pdf(tmp_path / "ok.pdf", ["Fine."])

    def read(path: Path) -> object:
        if path.name == "broken.pdf":
            raise RecursionError("pypdf went in circles")
        from app.ingest.pdf import read_pdf

        return read_pdf(path)

    indexer = Indexer(
        pg.pool,
        FakeEmbedder(),
        documents_dir=tmp_path,
        embed_model="nomic-embed-text",
        chunk_size=400,
        chunk_overlap=80,
        read=read,  # type: ignore[arg-type]
    )
    report = await indexer.sync()

    assert (report.added, report.failed) == (1, 1)
    assert await rows(pg, "SELECT path, status, error FROM documents ORDER BY path") == [
        ("broken.pdf", "failed", "Could not read the PDF (RecursionError)"),
        ("ok.pdf", "indexed", None),
    ]


@pytest.mark.integration
async def test_a_failed_file_is_retried_once_it_changes(pg: Database, tmp_path: Path) -> None:
    path = tmp_path / "a.pdf"
    path.write_bytes(b"still copying...")
    indexer = make_indexer(pg, FakeEmbedder(), tmp_path)
    assert (await indexer.sync()).failed == 1
    assert (await indexer.sync()).unchanged == 1  # not retried while it is the same

    write_pdf(path, ["Copied now."])
    report = await indexer.sync()

    assert report.updated == 1
    assert await rows(pg, "SELECT status, error FROM documents") == [("indexed", None)]


@pytest.mark.integration
async def test_missing_folder_is_reported(pg: Database, tmp_path: Path) -> None:
    report = await make_indexer(pg, FakeEmbedder(), tmp_path / "nope").sync()

    assert report.error is not None
    assert "does not exist" in report.error


@pytest.mark.integration
async def test_one_indexer_at_a_time(pg: Database, tmp_path: Path) -> None:
    write_pdf(tmp_path / "a.pdf", ["Text."])
    async with pg.pool.connection() as other_process:
        await other_process.execute("SELECT pg_advisory_lock(7310442020)")
        try:
            report = await make_indexer(pg, FakeEmbedder(), tmp_path).sync()
        finally:
            await other_process.execute("SELECT pg_advisory_unlock(7310442020)")

    assert report.error == "Another indexer is working on the folder; try again shortly"
    assert report.added == 0
    assert (await make_indexer(pg, FakeEmbedder(), tmp_path).sync()).added == 1
