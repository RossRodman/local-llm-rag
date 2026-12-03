from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.migrations import MIGRATIONS, load_migrations, migrate
from tests.conftest import FakeOllama, make_settings


def test_bundled_migrations_load() -> None:
    assert [m.version for m in MIGRATIONS][:1] == ["0001"]
    assert "CREATE EXTENSION IF NOT EXISTS vector" in MIGRATIONS[0].sql


def test_sorted_by_version(tmp_path: Path) -> None:
    (tmp_path / "0002_second.sql").write_text("SELECT 2;")
    (tmp_path / "0001_first.sql").write_text("SELECT 1;")

    assert [(m.version, m.name) for m in load_migrations(tmp_path)] == [
        ("0001", "first"),
        ("0002", "second"),
    ]


@pytest.mark.parametrize("filename", ["1_first.sql", "0001-first.sql", "0001_First.sql"])
def test_rejects_bad_file_names(tmp_path: Path, filename: str) -> None:
    (tmp_path / filename).write_text("SELECT 1;")

    with pytest.raises(ValueError, match=r"0001_name\.sql"):
        load_migrations(tmp_path)


def test_rejects_duplicate_versions(tmp_path: Path) -> None:
    (tmp_path / "0001_a.sql").write_text("SELECT 1;")
    (tmp_path / "0001_b.sql").write_text("SELECT 1;")

    with pytest.raises(ValueError, match="share a version"):
        load_migrations(tmp_path)


@pytest.mark.integration
async def test_migrate_applies_once(database_url: str, tmp_path: Path) -> None:
    (tmp_path / "0001_table.sql").write_text(
        "CREATE TABLE migration_test (id int); INSERT INTO migration_test VALUES (1);"
    )
    migrations = load_migrations(tmp_path)

    async with await psycopg.AsyncConnection.connect(database_url, autocommit=True) as conn:
        # A schema of its own, so the app's schema_migrations is left alone.
        await conn.execute("DROP SCHEMA IF EXISTS migration_test CASCADE")
        await conn.execute("CREATE SCHEMA migration_test")
        await conn.execute("SET search_path TO migration_test")
        try:
            assert await migrate(conn, migrations) == ["0001"]
            assert await migrate(conn, migrations) == []

            cursor = await conn.execute("SELECT count(*) FROM migration_test")
            assert await cursor.fetchone() == (1,)
        finally:
            await conn.execute("DROP SCHEMA migration_test CASCADE")


@pytest.mark.integration
def test_server_starts_against_real_postgres(database_url: str) -> None:
    app = create_app(make_settings(database_url=database_url), ollama=FakeOllama())

    with TestClient(app) as client:
        database = client.get("/api/status").json()["components"][0]

    assert database["ok"] is True
    assert database["version"].startswith("PostgreSQL ")
    assert ", pgvector " in database["version"]
