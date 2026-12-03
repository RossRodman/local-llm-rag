"""The Postgres connection pool."""

from dataclasses import dataclass

from psycopg_pool import AsyncConnectionPool

from app.migrations import MIGRATIONS, migrate


@dataclass(frozen=True)
class DatabaseInfo:
    postgres: str
    pgvector: str | None


class Database:
    def __init__(self, url: str, *, max_size: int = 10) -> None:
        self.pool = AsyncConnectionPool(
            url,
            min_size=1,
            max_size=max_size,
            open=False,
            kwargs={"autocommit": True},
        )

    async def open(self, *, wait_seconds: float = 30.0) -> None:
        """Connect (waiting for Postgres to come up) and bring the schema up to date."""
        await self.pool.open(wait=True, timeout=wait_seconds)
        async with self.pool.connection() as conn:
            await migrate(conn, MIGRATIONS)

    async def close(self) -> None:
        await self.pool.close()

    async def info(self) -> DatabaseInfo:
        async with self.pool.connection(timeout=5.0) as conn:
            cursor = await conn.execute(
                "SELECT current_setting('server_version'),"
                " (SELECT extversion FROM pg_extension WHERE extname = 'vector')"
            )
            row = await cursor.fetchone()
        assert row is not None
        # "17.6 (Debian 17.6-1.pgdg12+1)" -> "17.6"
        return DatabaseInfo(postgres=row[0].split(" ", 1)[0], pgvector=row[1])
