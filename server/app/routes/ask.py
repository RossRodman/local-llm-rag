from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from app.answers import Answerer, DoneEvent, ErrorEvent, Source, SourcesEvent, Timings
from app.ollama import model_ref
from app.routes.models import chat_model_or_422

router = APIRouter(prefix="/api", tags=["ask"])


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class Question(BaseModel):
    question: QuestionText
    # Stream the answer as it is written (one JSON event per line), or wait for all of it.
    stream: bool = True
    # A downloaded chat model to answer with, instead of CHAT_MODEL.
    model: str | None = Field(default=None, min_length=1, max_length=200)


class Answer(BaseModel):
    question: str
    answer: str
    model: str
    sources: list[Source]
    citations: list[int]
    invalid_citations: list[int]
    not_found: bool
    cut_off: bool = False
    timings: Timings


_STREAM_DESCRIPTION = """\
With `"stream": true` (the default) the answer comes as newline-delimited JSON,
one event per line:

- `{"type": "sources", "sources": [...]}`: the numbered passages the model reads
- `{"type": "token", "text": "..."}`: the next piece of the answer, many times
- `{"type": "done", "answer": "...", "citations": [1, 3], "invalid_citations": [],
  "not_found": false, "timings": {...}}`: the whole answer, with its citations checked
- `{"type": "error", "message": "..."}`: instead of `done`, when Ollama fails

With `"stream": false` the response is one JSON object.

`model` picks another downloaded chat model for this question (see `GET /api/models`).
"""


@router.post(
    "/ask",
    response_model=Answer,
    description=_STREAM_DESCRIPTION,
    responses={200: {"content": {"application/x-ndjson": {}}}},
)
async def ask(request: Request, body: Question) -> StreamingResponse | Answer:
    """Answer a question from the documents, citing the passages used."""
    answerer: Answerer = request.app.state.answerer
    model = answerer.chat_model
    if body.model and model_ref(body.model) != model_ref(model):
        model = await chat_model_or_422(request.app.state.ollama, body.model)

    if body.stream:
        return StreamingResponse(
            _lines(answerer, body.question, model),
            media_type="application/x-ndjson",
            # Proxies must pass each line on as it comes.
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    sources: list[Source] = []
    async for event in answerer.ask(body.question, model=model):
        if isinstance(event, SourcesEvent):
            sources = event.sources
        elif isinstance(event, ErrorEvent):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, event.message)
        elif isinstance(event, DoneEvent):
            return Answer(
                question=body.question,
                sources=sources,
                **event.model_dump(exclude={"type"}),
            )
    raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "The answer did not finish")


async def _lines(answerer: Answerer, question: str, model: str) -> AsyncIterator[str]:
    async for event in answerer.ask(question, model=model):
        yield event.model_dump_json() + "\n"
