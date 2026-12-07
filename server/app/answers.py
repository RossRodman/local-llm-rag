"""Answers a question from the documents, citing the passages it used.

The question is embedded, the closest passages are found (see retrieval.py)
and numbered, and the chat model is asked to answer from them only, citing
each one as [1], [2]. The answer streams back as it is written. At the end,
the citations are checked: a number that isn't one of the sources the model
was given is reported as invalid, never linked.
"""

import contextlib
import logging
import re
import time
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from typing import Literal, Protocol

from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

from app import retrieval
from app.ingest.embeddings import query_prefix
from app.ollama import ChatChunk, ChatMessage, ChatStats, OllamaError
from app.retrieval import Hit

log = logging.getLogger(__name__)

NOT_FOUND = "I couldn't find this in the documents."
NO_DOCUMENTS = (
    "There are no indexed documents to answer from yet. "
    "Add PDFs to the documents folder; they are indexed within a minute."
)

SYSTEM_PROMPT = f"""\
You answer questions about the user's documents. You are given numbered sources: \
passages from those documents. Answer from the sources only.

Rules:
- Use only what the sources say. Never add facts from your own knowledge.
- Cite the source of every statement with its number in square brackets, \
right after the statement, like this: The lease ends in May [2]. \
Use several numbers when several sources say it: [1][3].
- Cite only the numbers of the sources you were given.
- If the sources don't answer the question, reply with exactly this sentence \
and nothing else: {NOT_FOUND}
- If they answer only part of it, answer that part and say what is missing.
- Answer in the language of the question. Be concise: a few sentences, or a short list.\
"""

# [1], [12], [1, 3] and [1; 3]. [1][3] is two of them.
_CITATION = re.compile(r"\[(\d{1,3}(?:\s*[,;]\s*\d{1,3})*)\]")


def find_citations(text: str) -> list[int]:
    """The source numbers cited in the text, in order of first appearance."""
    seen: dict[int, None] = {}
    for match in _CITATION.finditer(text):
        for number in re.split(r"[,;]", match.group(1)):
            seen.setdefault(int(number), None)
    return list(seen)


def check_citations(text: str, source_count: int) -> tuple[list[int], list[int]]:
    """(valid, invalid): an invalid number names no source the model was given."""
    cited = find_citations(text)
    return (
        [n for n in cited if 1 <= n <= source_count],
        [n for n in cited if not 1 <= n <= source_count],
    )


def explain(error: OllamaError, model: str) -> str:
    """Ollama's message, with what to do about the usual causes."""
    message = str(error)
    lowered = message.casefold()
    if "not found" in lowered and "model" in lowered:
        return f"{message}. Download it once, with internet: ollama pull {model}"
    if "signal: killed" in lowered or "out of memory" in lowered:
        return (
            f"{message}. The model ran out of memory: use a smaller one, or a smaller "
            "CHAT_CONTEXT, or give Docker more memory."
        )
    return message


def is_not_found(answer: str) -> bool:
    return answer.strip().casefold().startswith(NOT_FOUND[:-1].casefold())


def describe_source(n: int, hit: Hit) -> str:
    pages = (
        f"page {hit.page_start}"
        if hit.page_start == hit.page_end
        else f"pages {hit.page_start}-{hit.page_end}"
    )
    title = f' ("{hit.title}")' if hit.title else ""
    return f"[{n}] {hit.path}{title}, {pages}\n{hit.text}"


# Repeated after the question: models follow what they read last. Without it,
# llama3.2:3b answered all 16 benchmark questions right but cited the page in
# only 5; with it, in 15 (see benchmarks/). The 1-1.5B models do worse with it,
# but they are unreliable here either way.
REMINDER = (
    "Answer from the sources above. Put the number of the source in square brackets "
    f"after each statement, like [1]. If they don't answer the question, reply: {NOT_FOUND}"
)


def build_messages(question: str, hits: Sequence[Hit]) -> list[ChatMessage]:
    sources = "\n\n".join(describe_source(n, hit) for n, hit in enumerate(hits, start=1))
    return [
        ChatMessage("system", SYSTEM_PROMPT),
        ChatMessage("user", f"Sources:\n\n{sources}\n\nQuestion: {question}\n\n{REMINDER}"),
    ]


# The events of an answer, sent one JSON object per line.


class Source(Hit):
    n: int  # the number the model cites it by


class SourcesEvent(BaseModel):
    type: Literal["sources"] = "sources"
    sources: list[Source]


class TokenEvent(BaseModel):
    type: Literal["token"] = "token"
    text: str


class Timings(BaseModel):
    # Embedding the question and searching.
    retrieval_ms: int
    # From the question to the first word of the answer (includes loading the model).
    first_token_ms: int | None
    total_ms: int
    prompt_tokens: int | None
    answer_tokens: int | None
    tokens_per_second: float | None


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    answer: str
    model: str
    # Source numbers the answer cites, in order, and numbers that match no source.
    citations: list[int]
    invalid_citations: list[int]
    # The model said the documents don't answer the question.
    not_found: bool
    # The answer reached ANSWER_TOKENS and was stopped there, unfinished.
    cut_off: bool = False
    timings: Timings


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


AnswerEvent = SourcesEvent | TokenEvent | DoneEvent | ErrorEvent


class AnswerModel(Protocol):
    async def embed(self, model: str, inputs: list[str]) -> list[list[float]]: ...

    def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        context_tokens: int,
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[ChatChunk]: ...


class Answerer:
    def __init__(
        self,
        pool: AsyncConnectionPool,
        ollama: AnswerModel,
        *,
        chat_model: str,
        embed_model: str,
        index_version: str,
        passages: int,
        context_tokens: int,
        temperature: float,
        answer_tokens: int,
    ) -> None:
        self._pool = pool
        self._ollama = ollama
        self.chat_model = chat_model
        self._embed_model = embed_model
        self._index_version = index_version
        self._passages = passages
        self._context_tokens = context_tokens
        self._temperature = temperature
        self._answer_tokens = answer_tokens

    async def ask(self, question: str, *, model: str | None = None) -> AsyncIterator[AnswerEvent]:
        """The sources first, then the answer piece by piece, then the checked result.

        `model` answers instead of the configured chat model. Ends with an
        ErrorEvent instead when Ollama or the search fails.
        """
        model = model or self.chat_model
        started = time.perf_counter()

        def ms() -> int:
            return round((time.perf_counter() - started) * 1000)

        try:
            hits = await self._search(question)
        except OllamaError as error:
            yield ErrorEvent(message=f"The question couldn't be embedded. {error}")
            return
        except Exception:
            log.exception("Search failed")
            yield ErrorEvent(message="The search failed; see the server log")
            return
        retrieval_ms = ms()
        sources = [Source(n=n, **hit.model_dump()) for n, hit in enumerate(hits, start=1)]
        yield SourcesEvent(sources=sources)

        if not sources:
            yield TokenEvent(text=NO_DOCUMENTS)
            yield _done(model, NO_DOCUMENTS, sources, None, retrieval_ms, None, ms(), True)
            return

        parts: list[str] = []
        stats: ChatStats | None = None
        first_token_ms: int | None = None
        messages = build_messages(question, hits)
        try:
            async with contextlib.aclosing(
                self._ollama.chat(
                    model,
                    messages,
                    context_tokens=self._context_tokens,
                    temperature=self._temperature,
                    max_tokens=self._answer_tokens,
                )
            ) as chunks:
                async for chunk in chunks:
                    if chunk.text:
                        if first_token_ms is None:
                            first_token_ms = ms()
                        parts.append(chunk.text)
                        yield TokenEvent(text=chunk.text)
                    stats = chunk.stats or stats
        except OllamaError as error:
            log.warning("The chat model failed: %s", error)
            yield ErrorEvent(message=explain(error, model))
            return

        answer = "".join(parts).strip()
        done = _done(model, answer, sources, stats, retrieval_ms, first_token_ms, ms(), None)
        log.info(
            "Answered with %s in %d ms: %d sources, cited %s%s",
            model,
            done.timings.total_ms,
            len(sources),
            done.citations or "none",
            f", invalid {done.invalid_citations}" if done.invalid_citations else "",
        )
        yield done

    async def _search(self, question: str) -> list[Hit]:
        [embedding] = await self._ollama.embed(
            self._embed_model, [query_prefix(self._embed_model) + question]
        )
        return await retrieval.search(
            self._pool,
            question=question,
            embedding=embedding,
            index_version=self._index_version,
            limit=self._passages,
        )


def _done(
    model: str,
    answer: str,
    sources: Sequence[Source],
    stats: ChatStats | None,
    retrieval_ms: int,
    first_token_ms: int | None,
    total_ms: int,
    not_found: bool | None,
) -> DoneEvent:
    valid, invalid = check_citations(answer, len(sources))
    return DoneEvent(
        answer=answer,
        model=model,
        citations=valid,
        invalid_citations=invalid,
        not_found=is_not_found(answer) if not_found is None else not_found,
        cut_off=stats.cut_off if stats else False,
        timings=Timings(
            retrieval_ms=retrieval_ms,
            first_token_ms=first_token_ms,
            total_ms=total_ms,
            prompt_tokens=stats.prompt_tokens if stats else None,
            answer_tokens=stats.answer_tokens if stats else None,
            tokens_per_second=(
                round(stats.answer_tokens / stats.answer_seconds, 1)
                if stats and stats.answer_seconds > 0
                else None
            ),
        ),
    )
