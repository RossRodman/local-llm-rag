"""Schema migrations: plain SQL files, applied once each, in order, at startup.

Files are named `NNNN_what_it_does.sql`. Applied versions are recorded in
`schema_migrations`; an advisory lock keeps two servers from migrating at once.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from psycopg import AsyncConnection

log = logging.getLogger(__name__)

_FILENAME = re.compile(r"^(?P<version>\d{4})_(?P<name>[a-z0-9_]+)\.sql$")

# Any constant works; it only has to be the same for every server.
_LOCK_ID = 7_310_442_019


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    sql: str


def load_migrations(directory: Path) -> list[Migration]:
    migrations: list[Migration] = []
    for path in sorted(directory.glob("*.sql")):
        match = _FILENAME.match(path.name)
        if not match:
            raise ValueError(f"Migration file name must look like 0001_name.sql: {path.name}")
        migrations.append(
            Migration(match["version"], match["name"], path.read_text(encoding="utf-8"))
        )

    versions = [migration.version for migration in migrations]
    if len(versions) != len(set(versions)):
        raise ValueError(f"Two migrations share a version in {directory}")
    return migrations


MIGRATIONS = load_migrations(Path(__file__).parent)


async def migrate(conn: AsyncConnection, migrations: list[Migration]) -> list[str]:
    """Apply the migrations that have not run yet; returns their versions."""
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version text PRIMARY KEY,"
            " name text NOT NULL,"
            " applied_at timestamptz NOT NULL DEFAULT now())"
        )
        cursor = await conn.execute("SELECT version FROM schema_migrations")
        done = {row[0] for row in await cursor.fetchall()}

        applied: list[str] = []
        for migration in migrations:
            if migration.version in done:
                continue
            log.info("Applying migration %s_%s", migration.version, migration.name)
            # The file may hold several statements: sent as-is, without parameters.
            await conn.execute(migration.sql.encode())
            await conn.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                (migration.version, migration.name),
            )
            applied.append(migration.version)
    return applied
