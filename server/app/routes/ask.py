from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from app.answers import Answerer, DoneEvent, ErrorEvent, Source, SourcesEvent, Timings

router = APIRouter(prefix="/api", tags=["ask"])


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class Question(BaseModel):
    question: QuestionText
    # Stream the answer as it is written (one JSON event per line), or wait for all of it.
    stream: bool = True


class Answer(BaseModel):
    question: str
    answer: str
    model: str
    sources: list[Source]
    citations: list[int]
    invalid_citations: list[int]
    not_found: bool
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
    if body.stream:
        return StreamingResponse(
            _lines(answerer, body.question),
            media_type="application/x-ndjson",
            # Proxies must pass each line on as it comes.
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    sources: list[Source] = []
    async for event in answerer.ask(body.question):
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


async def _lines(answerer: Answerer, question: str) -> AsyncIterator[str]:
    async for event in answerer.ask(question):
        yield event.model_dump_json() + "\n"
