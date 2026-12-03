from fastapi.testclient import TestClient

from app.db import DatabaseInfo
from tests.conftest import FakeDatabase, FakeOllama


def test_everything_ready(client: TestClient) -> None:
    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "components": [
            {
                "name": "database",
                "ok": True,
                "version": "PostgreSQL 17.6, pgvector 0.8.1",
                "error": None,
            },
            {"name": "ollama", "ok": True, "version": "Ollama 0.13.0", "error": None},
        ],
        "models": [
            {"role": "chat", "name": "llama3.2:3b", "installed": True},
            {"role": "embeddings", "name": "nomic-embed-text", "installed": True},
        ],
    }


def test_model_not_downloaded(client: TestClient, ollama: FakeOllama) -> None:
    ollama.models = {"nomic-embed-text:latest"}

    body = client.get("/api/status").json()

    assert body["status"] == "degraded"
    assert body["models"][0] == {"role": "chat", "name": "llama3.2:3b", "installed": False}
    assert body["models"][1]["installed"] is True


def test_model_with_another_tag_does_not_count(client: TestClient, ollama: FakeOllama) -> None:
    ollama.models = {"llama3.2:1b", "nomic-embed-text:v1.5"}

    body = client.get("/api/status").json()

    assert [model["installed"] for model in body["models"]] == [False, False]


def test_ollama_down(client: TestClient, ollama: FakeOllama) -> None:
    ollama.up = False

    body = client.get("/api/status").json()

    assert body["status"] == "degraded"
    assert body["components"][1] == {
        "name": "ollama",
        "ok": False,
        "version": None,
        "error": "Ollama is unreachable",
    }
    # Unknown, not "missing": Ollama can't be asked.
    assert [model["installed"] for model in body["models"]] == [None, None]


def test_database_down(client: TestClient, db: FakeDatabase) -> None:
    db.info_result = ConnectionError("connection refused")

    body = client.get("/api/status").json()

    assert body["status"] == "degraded"
    assert body["components"][0] == {
        "name": "database",
        "ok": False,
        "version": None,
        "error": "Postgres is unreachable",
    }
    # The internal error is logged, not sent to the browser.
    assert "refused" not in str(body)


def test_pgvector_missing(client: TestClient, db: FakeDatabase) -> None:
    db.info_result = DatabaseInfo(postgres="17.6", pgvector=None)

    body = client.get("/api/status").json()

    assert body["status"] == "degraded"
    assert body["components"][0] == {
        "name": "database",
        "ok": False,
        "version": "PostgreSQL 17.6",
        "error": "The pgvector extension is not installed",
    }


def test_status_still_answers_when_everything_is_down() -> None:
    from app.main import create_app
    from tests.conftest import make_settings

    app = create_app(
        make_settings(),
        db=FakeDatabase(info_result=TimeoutError()),
        ollama=FakeOllama(up=False),
    )
    with TestClient(app) as client:
        response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
