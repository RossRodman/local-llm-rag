"""Index the documents folder once, from the terminal.

python -m app.ingest            # in server/, or:
docker compose exec server python -m app.ingest
"""

import asyncio
import logging
import sys

from app.config import get_settings
from app.db import Database
from app.ingest.indexer import Indexer
from app.ollama import Ollama


async def main() -> int:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    db = Database(settings.database_url, max_size=2)
    ollama = Ollama(settings.ollama_url)
    try:
        await db.open()
        indexer = Indexer(
            db.pool,
            ollama,
            documents_dir=settings.documents_dir,
            embed_model=settings.embed_model,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            batch_size=settings.embed_batch_size,
        )
        report = await indexer.sync()
    finally:
        await ollama.aclose()
        await db.close()

    print(
        f"{report.added} added, {report.updated} updated, {report.unchanged} unchanged,"
        f" {report.removed} removed, {report.failed} failed"
    )
    if report.error:
        print(f"Stopped: {report.error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
