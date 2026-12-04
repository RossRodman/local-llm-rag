"""Finds the passages that answer a question: by meaning and by keywords.

Two searches run in one query:

- **Vectors**: the passages whose embedding is closest to the question's
  (cosine distance, exact: fast enough for tens of thousands of passages).
- **Keywords**: Postgres full-text search, any of the question's words, ranked
  by how many appear and how close together.

Their rankings are merged with Reciprocal Rank Fusion: a passage scores
1 / (60 + rank) in each list it appears in. Fusing ranks instead of raw scores
needs no tuning, and a passage both searches find comes first.
"""

from collections.abc import Sequence

from psycopg.rows import class_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

from app.documents import vector_literal

# The usual RRF constant: it keeps a single first place from outweighing
# agreement between the two lists.
RRF_K = 60


class Hit(BaseModel):
    chunk_id: int
    document_id: int
    path: str
    title: str | None
    page_start: int
    page_end: int
    text: str
    score: float
    # 1-based place in each search, or None when that search didn't find it.
    vector_rank: int | None
    keyword_rank: int | None
    # Cosine similarity to the question, -1 to 1.
    similarity: float


_SEARCH = """
WITH
current_chunks AS (
    SELECT c.id, c.embedding, c.tsv
    FROM chunks c JOIN documents d ON d.id = c.document_id
    WHERE d.index_version = %(index_version)s
),
by_vector AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> %(vector)s::vector) AS rank
    FROM current_chunks
    ORDER BY embedding <=> %(vector)s::vector
    LIMIT %(candidates)s
),
query AS (
    -- Any of the words, not all of them: a question has words no passage repeats.
    SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS q
),
by_keyword AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank_cd(tsv, q) DESC, id) AS rank
    FROM current_chunks, query
    WHERE tsv @@ q
    ORDER BY ts_rank_cd(tsv, q) DESC, id
    LIMIT %(candidates)s
),
fused AS (
    SELECT id, v.rank AS vector_rank, k.rank AS keyword_rank,
           coalesce(1.0 / (%(rrf_k)s + v.rank), 0)
             + coalesce(1.0 / (%(rrf_k)s + k.rank), 0) AS score
    FROM by_vector v FULL JOIN by_keyword k USING (id)
)
SELECT c.id AS chunk_id, d.id AS document_id, d.path, d.title,
       c.page_start, c.page_end, c.text,
       f.score::float8 AS score, f.vector_rank, f.keyword_rank,
       (1 - (c.embedding <=> %(vector)s::vector))::float8 AS similarity
FROM fused f
JOIN chunks c ON c.id = f.id
JOIN documents d ON d.id = c.document_id
ORDER BY f.score DESC, f.vector_rank NULLS LAST, c.id
LIMIT %(limit)s
"""


async def search(
    pool: AsyncConnectionPool,
    *,
    question: str,
    embedding: Sequence[float],
    index_version: str,
    limit: int,
    candidates: int = 40,
) -> list[Hit]:
    """The best `limit` passages for the question, best first.

    Only passages indexed with `index_version` are searched: while the files are
    being indexed again with another model, the old vectors don't compare.
    """
    async with pool.connection() as conn:
        cursor = conn.cursor(row_factory=class_row(Hit))
        await cursor.execute(
            _SEARCH,
            {
                "index_version": index_version,
                "vector": vector_literal(embedding),
                "question": question,
                "candidates": max(candidates, limit),
                "rrf_k": RRF_K,
                "limit": limit,
            },
        )
        return await cursor.fetchall()
