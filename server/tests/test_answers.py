from collections.abc import Sequence
from typing import Any

import pytest

from app import retrieval
from app.answers import (
    NO_DOCUMENTS,
    NOT_FOUND,
    REMINDER,
    Answerer,
    AnswerEvent,
    DoneEvent,
    ErrorEvent,
    SourcesEvent,
    TokenEvent,
    build_messages,
    check_citations,
    explain,
    find_citations,
    is_not_found,
)
from app.ollama import OllamaError
from app.retrieval import Hit
from tests.conftest import FakeChat


def hit(n: int, *, path: str = "rules.pdf", pages: tuple[int, int] = (1, 1)) -> Hit:
    return Hit(
        chunk_id=n,
        document_id=1,
        path=path,
        title=None,
        page_start=pages[0],
        page_end=pages[1],
        text=f"Passage {n}.",
        score=0.03,
        vector_rank=n,
        keyword_rank=None,
        similarity=0.8,
    )


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("No citations.", []),
        ("Noon [1].", [1]),
        ("Noon [2][1]. One [2].", [2, 1]),
        ("Noon [1, 3] and [2; 4].", [1, 3, 2, 4]),
        ("Source [12].", [12]),
        ("A list [a] or [ 1 ] or [1-2] is not a citation.", []),
    ],
)
def test_find_citations(text: str, cited: list[int]) -> None:
    assert find_citations(text) == cited


def test_check_citations_flags_numbers_that_match_no_source() -> None:
    assert check_citations("Noon [1][7]. One [0][3].", 3) == ([1, 3], [7, 0])


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (NOT_FOUND, True),
        ("  i couldn't find this in the documents", True),
        ("I couldn't find this in the documents. The closest is [2].", True),
        ("Lunch is at noon [1].", False),
    ],
)
def test_is_not_found(answer: str, expected: bool) -> None:
    assert is_not_found(answer) is expected


@pytest.mark.parametrize(
    ("message", "hint"),
    [
        ("Ollama: model 'qwen2.5:7b' not found", "ollama pull qwen2.5:7b"),
        ("Ollama: llama-server process has terminated: signal: killed", "out of memory"),
        ("Ollama: something else", None),
    ],
)
def test_explain(message: str, hint: str | None) -> None:
    explained = explain(OllamaError(message), "qwen2.5:7b")

    assert explained.startswith(message)
    if hint:
        assert hint in explained
    else:
        assert explained == message


def test_build_messages_numbers_the_sources() -> None:
    system, user = build_messages(
        "When is lunch?",
        [hit(1), hit(2, path="hr/handbook.pdf", pages=(3, 4)).model_copy(update={"title": "HR"})],
    )

    assert system.role == "system"
    assert "[1]" in system.content
    assert NOT_FOUND in system.content
    assert user.role == "user"
    assert user.content == (
        "Sources:\n\n"
        "[1] rules.pdf, page 1\nPassage 1.\n\n"
        '[2] hr/handbook.pdf ("HR"), pages 3-4\nPassage 2.\n\n'
        "Question: When is lunch?\n\n" + REMINDER
    )


@pytest.fixture
def found(monkeypatch: pytest.MonkeyPatch) -> list[Hit]:
    """What the search returns; the database isn't used."""
    hits = [hit(1), hit(2)]

    async def search(_pool: object, **_: Any) -> list[Hit]:
        return hits

    monkeypatch.setattr(retrieval, "search", search)
    return hits


def make_answerer(model: FakeChat) -> Answerer:
    return Answerer(
        None,  # type: ignore[arg-type]  # the search is replaced
        model,
        chat_model="llama3.2:3b",
        embed_model="nomic-embed-text",
        index_version="v",
        passages=6,
        context_tokens=8192,
        temperature=0.1,
        answer_tokens=1024,
    )


async def events(model: FakeChat, question: str = "When is lunch?") -> list[AnswerEvent]:
    return [event async for event in make_answerer(model).ask(question)]


def tokens(events: Sequence[AnswerEvent]) -> str:
    return "".join(event.text for event in events if isinstance(event, TokenEvent))


async def test_streams_sources_tokens_then_the_checked_answer(found: list[Hit]) -> None:
    model = FakeChat("Lunch is at noon [1][9].")

    result = await events(model)

    first, *middle, last = result
    assert isinstance(first, SourcesEvent)
    assert [source.n for source in first.sources] == [1, 2]
    assert len(middle) > 1
    assert tokens(middle) == "Lunch is at noon [1][9]."
    assert isinstance(last, DoneEvent)
    assert last.answer == "Lunch is at noon [1][9]."
    assert last.citations == [1]
    assert last.invalid_citations == [9]
    assert last.not_found is False
    assert last.cut_off is False
    assert last.model == "llama3.2:3b"
    assert last.timings.prompt_tokens == 100
    assert last.timings.tokens_per_second == 20.0
    assert last.timings.first_token_ms is not None


async def test_the_question_is_embedded_as_a_query(found: list[Hit]) -> None:
    model = FakeChat()

    await events(model)

    assert model.texts == ["search_query: When is lunch?"]
    assert "Question: When is lunch?" in model.chats[0][1].content


async def test_an_answer_stopped_at_the_length_limit(found: list[Hit]) -> None:
    model = FakeChat("Lunch, lunch, lunch")
    model.cut_off = True

    done = (await events(model))[-1]

    assert model.max_tokens == [1024]
    assert isinstance(done, DoneEvent)
    assert done.cut_off is True


async def test_not_found(found: list[Hit]) -> None:
    done = (await events(FakeChat(NOT_FOUND)))[-1]

    assert isinstance(done, DoneEvent)
    assert done.not_found is True
    assert done.citations == []


async def test_no_documents_skips_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def search(_pool: object, **_: Any) -> list[Hit]:
        return []

    monkeypatch.setattr(retrieval, "search", search)
    model = FakeChat()

    sources, token, done = await events(model)

    assert isinstance(sources, SourcesEvent)
    assert sources.sources == []
    assert isinstance(token, TokenEvent)
    assert token.text == NO_DOCUMENTS
    assert isinstance(done, DoneEvent)
    assert done.not_found is True
    assert model.chats == []


async def test_embedding_fails(found: list[Hit]) -> None:
    model = FakeChat()
    model.error = OllamaError("Ollama: model 'nomic-embed-text' not found")

    [error] = await events(model)

    assert isinstance(error, ErrorEvent)
    assert error.message == (
        "The question couldn't be embedded. Ollama: model 'nomic-embed-text' not found"
    )


async def test_search_fails(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def search(_pool: object, **_: Any) -> list[Hit]:
        raise RuntimeError("connection lost")

    monkeypatch.setattr(retrieval, "search", search)

    [error] = await events(FakeChat())

    assert isinstance(error, ErrorEvent)
    assert error.message == "The search failed; see the server log"
    assert "connection lost" in caplog.text


async def test_chat_fails_midway(found: list[Hit]) -> None:
    model = FakeChat()
    model.chat_error = OllamaError("Ollama: out of memory")

    result = await events(model)

    assert isinstance(result[0], SourcesEvent)
    assert isinstance(result[1], TokenEvent)
    error = result[-1]
    assert isinstance(error, ErrorEvent)
    assert error.message.startswith("Ollama: out of memory. The model ran out of memory")
