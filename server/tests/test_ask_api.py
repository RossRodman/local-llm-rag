import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database
from app.main import create_app
from app.ollama import OllamaError
from tests.conftest import FakeChat, FakeOllama, make_settings
from tests.pdfs import write_pdf

pytestmark = pytest.mark.integration


class ChatOllama(FakeOllama, FakeChat):
    def __init__(self) -> None:
        FakeOllama.__init__(self)
        FakeChat.__init__(self, "Lunch is from noon to one [1].")


@pytest.fixture
def model() -> ChatOllama:
    return ChatOllama()


@pytest.fixture
async def app(pg: Database, tmp_path: Path, model: ChatOllama) -> AsyncIterator[FastAPI]:
    write_pdf(tmp_path / "rules.pdf", ["Lunch is from noon to one."])
    write_pdf(tmp_path / "parking.pdf", ["Parking is in the back."])
    application = create_app(
        make_settings(documents_dir=tmp_path, answer_passages=3), db=pg, ollama=model, watch=False
    )
    async with application.router.lifespan_context(application):
        await application.state.indexer.sync()
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def ask_streaming(client: httpx.AsyncClient, question: str) -> list[dict[str, Any]]:
    async with client.stream("POST", "/api/ask", json={"question": question}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/x-ndjson"
        assert response.headers["x-accel-buffering"] == "no"
        return [json.loads(line) async for line in response.aiter_lines() if line]


async def test_streams_the_answer(client: httpx.AsyncClient, model: ChatOllama) -> None:
    sources, *tokens, done = await ask_streaming(client, "  When is lunch?  ")

    assert sources["type"] == "sources"
    assert [s["n"] for s in sources["sources"]] == [1, 2]
    lunch = next(s for s in sources["sources"] if s["text"].startswith("Lunch"))
    assert lunch["path"] == "rules.pdf"
    assert lunch["page_start"] == lunch["page_end"] == 1
    assert lunch["keyword_rank"] == 1

    assert {t["type"] for t in tokens} == {"token"}
    assert "".join(t["text"] for t in tokens) == "Lunch is from noon to one [1]."

    assert done["type"] == "done"
    assert done["citations"] == [1]
    assert done["invalid_citations"] == []
    assert done["not_found"] is False
    assert done["model"] == "llama3.2:3b"
    assert done["timings"]["retrieval_ms"] >= 0

    # The model was given the passages, numbered, and the question as asked.
    prompt = model.chats[0][-1].content
    assert f"[{lunch['n']}] rules.pdf, page 1\nLunch is from noon to one." in prompt
    assert prompt.endswith("Question: When is lunch?")


async def test_whole_answer_at_once(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/ask", json={"question": "When is lunch?", "stream": False})

    assert response.status_code == 200
    body = response.json()
    assert body["question"] == "When is lunch?"
    assert body["answer"] == "Lunch is from noon to one [1]."
    assert body["citations"] == [1]
    assert len(body["sources"]) == 2
    assert "type" not in body


async def test_ollama_fails(client: httpx.AsyncClient, model: ChatOllama) -> None:
    model.chat_error = OllamaError("Ollama: model 'llama3.2:3b' not found")

    events = await ask_streaming(client, "When is lunch?")
    response = await client.post("/api/ask", json={"question": "When is lunch?", "stream": False})

    message = (
        "Ollama: model 'llama3.2:3b' not found. "
        "Download it once, with internet: ollama pull llama3.2:3b"
    )
    assert events[-1] == {"type": "error", "message": message}
    assert response.status_code == 502
    assert response.json() == {"detail": message}


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001])
async def test_bad_questions(client: httpx.AsyncClient, question: str) -> None:
    response = await client.post("/api/ask", json={"question": question})

    assert response.status_code == 422
