from collections.abc import Sequence

import pytest

from app import documents
from app.db import Database
from app.documents import FileFacts
from app.ingest.chunking import Chunk
from app.retrieval import RRF_K, search

pytestmark = pytest.mark.integration

VERSION = "test-model|chunks 1200/200|v1"


async def add(
    pg: Database,
    path: str,
    passages: Sequence[tuple[str, list[float]]],
    *,
    version: str = VERSION,
) -> None:
    await documents.save_indexed(
        pg.pool,
        FileFacts(path=path, sha256=path, size_bytes=1, mtime_ns=1),
        title=None,
        pages=len(passages),
        index_version=version,
        chunks=[
            Chunk(ordinal=n, page_start=n + 1, page_end=n + 1, text=text)
            for n, (text, _) in enumerate(passages)
        ],
        embeddings=[embedding for _, embedding in passages],
    )


async def find(pg: Database, question: str, embedding: list[float], limit: int = 5) -> list[str]:
    hits = await search(
        pg.pool, question=question, embedding=embedding, index_version=VERSION, limit=limit
    )
    return [hit.text for hit in hits]


@pytest.fixture
async def library(pg: Database) -> Database:
    await add(
        pg,
        "handbook.pdf",
        [
            ("Lunch is served from noon to one in the canteen.", [1.0, 0.0, 0.0]),
            ("Parking spaces are assigned by the office manager.", [0.0, 1.0, 0.0]),
            ("The network has six encoder layers.", [0.0, 0.0, 1.0]),
        ],
    )
    await add(pg, "menu.pdf", [("Soup of the day, salads and sandwiches.", [0.9, 0.1, 0.0])])
    return pg


async def test_closest_by_meaning(library: Database) -> None:
    # No word in common with the passages: the vectors alone decide.
    assert (await find(library, "What's to eat?", [1.0, 0.05, 0.0], limit=2)) == [
        "Lunch is served from noon to one in the canteen.",
        "Soup of the day, salads and sandwiches.",
    ]


async def test_keywords_are_stemmed(library: Database) -> None:
    # Far by meaning, but "layer" matches "layers".
    hits = await search(
        library.pool,
        question="How many layer?",
        embedding=[0.0, 1.0, 0.0],
        index_version=VERSION,
        limit=4,
    )

    layers = next(hit for hit in hits if "layers" in hit.text)
    assert layers.keyword_rank == 1
    assert layers.vector_rank is not None


async def test_found_by_both_comes_first(library: Database) -> None:
    # The vector prefers the menu; the keyword "parking" names the other passage.
    hits = await search(
        library.pool,
        question="parking",
        embedding=[0.6, 0.5, 0.0],
        index_version=VERSION,
        limit=3,
    )

    assert hits[0].text.startswith("Parking")
    assert hits[0].vector_rank == 3
    assert hits[0].keyword_rank == 1
    assert hits[0].score == pytest.approx(1 / (RRF_K + 3) + 1 / (RRF_K + 1))
    assert hits[0].path == "handbook.pdf"
    assert hits[0].page_start == 2
    assert -1 <= hits[0].similarity <= 1


async def test_only_stop_words(library: Database) -> None:
    assert len(await find(library, "what is it?", [0.0, 0.0, 1.0])) == 4


async def test_other_index_versions_are_ignored(library: Database) -> None:
    # Another embedding model, with another dimension: indexed, but not comparable.
    await add(library, "new.pdf", [("Lunch moved to eleven.", [1.0, 0.0])], version="other")

    texts = await find(library, "lunch", [1.0, 0.0, 0.0])

    assert "Lunch moved to eleven." not in texts
    assert texts[0].startswith("Lunch is served")


async def test_limit_and_nothing_indexed(pg: Database) -> None:
    assert await find(pg, "lunch", [1.0, 0.0, 0.0]) == []

    await add(pg, "a.pdf", [(f"Lunch rule {n}.", [1.0, float(n), 0.0]) for n in range(10)])

    assert len(await find(pg, "lunch", [1.0, 0.0, 0.0], limit=3)) == 3
