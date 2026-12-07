import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.answers import Source
from app.bench import report
from app.bench.runner import BenchError, Runner
from app.bench.scoring import Question, Result, load_questions, mentions, score, summarize

SAMPLES = Path(__file__).parents[2] / "samples"


def source(n: int, path: str, page: int, last_page: int | None = None) -> Source:
    return Source(
        n=n,
        chunk_id=n,
        document_id=1,
        path=path,
        title=None,
        page_start=page,
        page_end=last_page or page,
        text="...",
        score=0.03,
        vector_rank=n,
        keyword_rank=None,
        similarity=0.7,
    )


RENT = Question(question="Rent?", expect=["1,850|1850"], source="lease.pdf", page=1)
PARKING = Question(question="Parking?", not_found=True)


@pytest.mark.parametrize(
    ("answer", "expected", "found"),
    [
        ("The rent is $1,850 per month [1].", "1,850|1850", True),
        ("It is 1850 dollars.", "1,850|1850", True),
        ("It is $18,500.", "1,850|1850", False),
        ("25 days [2].", "25", True),
        ("250 days.", "25", False),
        ("1.25 days.", "25", False),
        ("Two Years of warranty.", "2 years|two years", True),
        ("It overheated.", "overheat", True),
        ("Capacity: 1.7 litres.", "1.7", True),
        ("Capacity: 1.75 litres.", "1.7", False),
    ],
)
def test_mentions(answer: str, expected: str, found: bool) -> None:
    assert mentions(answer, expected) is found


def test_the_sample_questions_load() -> None:
    questions = load_questions(SAMPLES / "questions.toml")

    assert len(questions) >= 15
    assert sum(q.not_found for q in questions) >= 2
    pdfs = {path.name for path in SAMPLES.glob("*.pdf")}
    assert {q.source for q in questions if q.source} <= pdfs


def test_a_question_needs_an_answer_or_not_found(tmp_path: Path) -> None:
    path = tmp_path / "questions.toml"
    path.write_text('[[question]]\nquestion = "Rent?"\nexpect = ["1,850"]\n')

    with pytest.raises(ValueError, match="needs expect, source and page"):
        load_questions(path)


def test_a_right_answer_citing_the_page() -> None:
    sources = [source(1, "other.pdf", 3), source(2, "docs/lease.pdf", 1, 2)]

    result = score(
        RENT,
        answer="The rent is $1,850 [2].",
        sources=sources,
        citations=[2],
        invalid_citations=[],
        not_found=False,
    )

    assert (result.correct, result.found_at, result.cites_source) == (True, 2, True)


def test_a_right_answer_citing_another_page() -> None:
    sources = [source(1, "other.pdf", 3), source(2, "lease.pdf", 1)]

    result = score(
        RENT,
        answer="The rent is $1,850 [1][7].",
        sources=sources,
        citations=[1],
        invalid_citations=[7],
        not_found=False,
    )

    assert (result.correct, result.cites_source, result.invalid_citations) == (True, False, [7])


def test_refusing_an_answerable_question() -> None:
    result = score(
        RENT,
        answer="I couldn't find this in the documents.",
        sources=[source(1, "lease.pdf", 1)],
        citations=[],
        invalid_citations=[],
        not_found=True,
    )

    assert (result.correct, result.refused, result.found_at) == (False, True, 1)


@pytest.mark.parametrize(("not_found", "correct"), [(True, True), (False, False)])
def test_a_question_the_documents_dont_answer(not_found: bool, correct: bool) -> None:
    result = score(
        PARKING, answer="...", sources=[], citations=[], invalid_citations=[], not_found=not_found
    )

    assert result.correct is correct


def test_summarize_leaves_the_first_answer_out_of_the_speed() -> None:
    def result(first_token_ms: int, correct: bool = True) -> Result:
        return Result(
            question="q",
            not_found_expected=False,
            answer="a",
            correct=correct,
            cites_source=correct,
            first_token_ms=first_token_ms,
            tokens_per_second=20.0,
            total_ms=first_token_ms + 1000,
        )

    summary = summarize([result(9000), result(500), result(700, correct=False), result(600)])

    assert summary.first_token_ms == 600
    assert (summary.correct, summary.cites_source, summary.answerable) == (3, 3, 4)
    assert summary.tokens_per_second == 20.0


def _answer(question: str, model: str) -> dict[str, Any]:
    rent = "rent" in question.casefold()
    text = "The rent is $1,850 [1]." if rent else "I couldn't find this in the documents."
    return {
        "question": question,
        "answer": text,
        "model": model,
        "sources": [source(1, "lease.pdf", 1).model_dump()],
        "citations": [1] if rent else [],
        "invalid_citations": [],
        "not_found": not rent,
        "timings": {
            "retrieval_ms": 50,
            "first_token_ms": 400,
            "total_ms": 1500,
            "prompt_tokens": 900,
            "answer_tokens": 12,
            "tokens_per_second": 30.0,
        },
    }


class FakeServers:
    """The API server and Ollama, as httpx transports."""

    def __init__(self, *, indexed: list[str]) -> None:
        self.indexed = indexed
        self.asked: list[str] = []
        self.unloaded: list[str] = []
        self.loaded = ["nomic-embed-text:latest", "llama3.2:3b"]

    def api(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/models":
            models = [
                {
                    "name": name,
                    "family": None,
                    "parameter_size": "3.2B",
                    "quantization": "Q4_K_M",
                    "size_bytes": 2_000_000_000,
                    "chat": "embed" not in name,
                }
                for name in ("llama3.2:3b", "nomic-embed-text:latest", "qwen2.5:3b")
            ]
            return httpx.Response(
                200,
                json={
                    "chat_model": "llama3.2:3b",
                    "embed_model": "nomic-embed-text:latest",
                    "answer_passages": 6,
                    "chat_context": 8192,
                    "models": models,
                },
            )
        if request.url.path == "/api/documents":
            documents = [{"path": path, "status": "indexed"} for path in self.indexed]
            return httpx.Response(200, json={"documents": documents, "indexer": {}})
        if request.url.path == "/api/ask":
            body = json.loads(request.content)
            assert body["stream"] is False
            self.asked.append(body["model"])
            self.loaded.append(body["model"])
            return httpx.Response(200, json=_answer(body["question"], body["model"]))
        return httpx.Response(404)

    def ollama(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.13.0"})
        if request.url.path == "/api/ps":
            models = [
                {"name": name, "size": 3_000_000_000, "size_vram": 3_000_000_000}
                for name in dict.fromkeys(self.loaded)
            ]
            return httpx.Response(200, json={"models": models})
        if request.url.path == "/api/generate":
            body = json.loads(request.content)
            assert body["keep_alive"] == 0
            self.unloaded.append(body["model"])
            self.loaded = [name for name in self.loaded if name != body["model"]]
            return httpx.Response(200, json={"done": True})
        return httpx.Response(404)

    def runner(self) -> Runner:
        api = httpx.AsyncClient(transport=httpx.MockTransport(self.api), base_url="http://api")
        ollama = httpx.AsyncClient(
            transport=httpx.MockTransport(self.ollama), base_url="http://ollama"
        )
        return Runner(api, ollama)


async def test_runs_every_question_with_every_model() -> None:
    servers = FakeServers(indexed=["samples/lease.pdf"])

    bench = await servers.runner().run([RENT, PARKING], machine="Test machine")

    assert [run.model for run in bench.runs] == ["llama3.2:3b", "qwen2.5:3b"]
    assert servers.asked == ["llama3.2:3b"] * 2 + ["qwen2.5:3b"] * 2
    # Each model is measured alone: the one loaded before it is unloaded first.
    assert servers.unloaded == ["llama3.2:3b", "llama3.2:3b", "qwen2.5:3b"]
    run = bench.runs[0]
    assert (run.summary.correct, run.summary.said_not_found) == (1, 1)
    assert (run.memory_bytes, run.gpu_share) == (3_000_000_000, 1.0)
    assert run.cold_first_token_ms == 400
    assert (bench.ollama, bench.chat_context) == ("Ollama 0.13.0", 8192)

    markdown = report.markdown(bench, questions_file="samples/questions.toml")
    assert "# Benchmark: Test machine" in markdown
    assert "| `llama3.2:3b` (3.2B, Q4_K_M) | 1/1 | 1/1 | 1/1 | 0 |" in markdown
    assert "3.0 GB, GPU" in markdown
    assert "first for 1" in markdown


async def test_only_the_models_asked_for() -> None:
    servers = FakeServers(indexed=["lease.pdf"])

    bench = await servers.runner().run([RENT], machine="m", models=["qwen2.5:3b"])

    assert [run.model for run in bench.runs] == ["qwen2.5:3b"]


async def test_says_what_is_missing() -> None:
    servers = FakeServers(indexed=["lease.pdf"])
    with pytest.raises(BenchError, match=r"not chat models: llama3\.1:8b"):
        await servers.runner().run([RENT], machine="m", models=["llama3.1:8b"])

    with pytest.raises(BenchError, match="not chat models: nomic-embed-text:latest"):
        await servers.runner().run([RENT], machine="m", models=["nomic-embed-text"])

    servers = FakeServers(indexed=["handbook.pdf"])
    with pytest.raises(BenchError, match=r"Not indexed: lease.pdf. Copy the sample PDFs"):
        await servers.runner().run([RENT], machine="m")


async def test_a_failed_answer_is_scored_wrong() -> None:
    servers = FakeServers(indexed=["lease.pdf"])
    api = servers.api

    def failing(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ask":
            return httpx.Response(502, json={"detail": "Ollama is unreachable"})
        return api(request)

    servers.api = failing  # type: ignore[method-assign]
    bench = await servers.runner().run([RENT], machine="m", models=["llama3.2:3b"])

    [result] = bench.runs[0].results
    assert result.correct is False
    assert result.error == '502: {"detail":"Ollama is unreachable"}'
    assert bench.runs[0].summary.errors == 1
