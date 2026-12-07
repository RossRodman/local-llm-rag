"""The benchmark's questions, and how an answer to one is scored."""

import re
import statistics
import tomllib
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

from app.answers import Source


class Question(BaseModel):
    question: str = Field(min_length=1)
    # Text the answer must contain: every item, and "a|b" accepts either.
    expect: list[str] = []
    # Where the answer is: a file (its path, or the end of it) and a page.
    source: str | None = None
    page: int | None = Field(default=None, ge=1)
    # The documents don't answer it: the right answer says so.
    not_found: bool = False

    @model_validator(mode="after")
    def _answer_or_not_found(self) -> "Question":
        if self.not_found and (self.expect or self.source):
            raise ValueError(f"{self.question!r}: not_found takes no expect or source")
        if not self.not_found and not (self.expect and self.source and self.page):
            raise ValueError(f"{self.question!r}: needs expect, source and page")
        return self


def load_questions(path: Path) -> list[Question]:
    with path.open("rb") as file:
        data = tomllib.load(file)
    questions = [Question.model_validate(item) for item in data.get("question", [])]
    if not questions:
        raise ValueError(f"{path} has no [[question]]")
    return questions


def mentions(answer: str, expected: str) -> bool:
    """The answer contains one of the alternatives in `expected` ("2 years|two years").

    A number must stand alone: "25" is not found in "250" or "1.25".
    """
    for alternative in expected.split("|"):
        pattern = re.escape(alternative.strip())
        if alternative[:1].isdigit():
            pattern = r"(?<![\d.,])" + pattern
        if alternative[-1:].isdigit():
            pattern += r"(?![\d]|[.,]\d)"
        if re.search(pattern, answer, re.IGNORECASE):
            return True
    return False


def is_source(source: Source, question: Question) -> bool:
    """The passage comes from the page the question's answer is on."""
    if not (question.source and question.page):
        return False
    path = source.path
    return (path == question.source or path.endswith("/" + question.source)) and (
        source.page_start <= question.page <= source.page_end
    )


class Result(BaseModel):
    """One question, answered by one model."""

    question: str
    not_found_expected: bool
    answer: str
    error: str | None = None
    # The answer has the expected facts, or says "not found" when it should.
    correct: bool
    # Where the passage with the answer ranked among the sources (1 is first), if at all.
    found_at: int | None = None
    # The answer cites that passage.
    cites_source: bool = False
    # Said "not found" although the documents answer it.
    refused: bool = False
    invalid_citations: list[int] = []
    first_token_ms: int | None = None
    total_ms: int | None = None
    tokens_per_second: float | None = None


def score(
    question: Question,
    *,
    answer: str,
    sources: Sequence[Source],
    citations: Sequence[int],
    invalid_citations: Sequence[int],
    not_found: bool,
) -> Result:
    if question.not_found:
        return Result(
            question=question.question,
            not_found_expected=True,
            answer=answer,
            correct=not_found,
            invalid_citations=list(invalid_citations),
        )
    found_at = next((s.n for s in sources if is_source(s, question)), None)
    return Result(
        question=question.question,
        not_found_expected=False,
        answer=answer,
        correct=not not_found and all(mentions(answer, item) for item in question.expect),
        found_at=found_at,
        cites_source=any(is_source(s, question) for s in sources if s.n in citations),
        refused=not_found,
        invalid_citations=list(invalid_citations),
    )


def failed(question: Question, error: str) -> Result:
    return Result(
        question=question.question,
        not_found_expected=question.not_found,
        answer="",
        error=error,
        correct=False,
    )


class Summary(BaseModel):
    """A model's results over all the questions."""

    answerable: int
    correct: int  # of the answerable ones
    cites_source: int
    refused: int  # said "not found" to an answerable question
    unanswerable: int
    said_not_found: int  # of the unanswerable ones
    invalid_citations: int
    errors: int
    # Over the answers after the first, which also loads the model.
    first_token_ms: int | None
    tokens_per_second: float | None
    total_ms: int | None


def summarize(results: Sequence[Result]) -> Summary:
    answerable = [r for r in results if not r.not_found_expected]
    unanswerable = [r for r in results if r.not_found_expected]
    warm = [r for r in results[1:] if not r.error]

    def median(values: list[float]) -> float | None:
        return statistics.median(values) if values else None

    first_token = median([r.first_token_ms for r in warm if r.first_token_ms is not None])
    speed = median([r.tokens_per_second for r in warm if r.tokens_per_second is not None])
    total = median([r.total_ms for r in warm if r.total_ms is not None])
    return Summary(
        answerable=len(answerable),
        correct=sum(r.correct for r in answerable),
        cites_source=sum(r.cites_source for r in answerable),
        refused=sum(r.refused for r in answerable),
        unanswerable=len(unanswerable),
        said_not_found=sum(r.correct for r in unanswerable),
        invalid_citations=sum(len(r.invalid_citations) for r in results),
        errors=sum(r.error is not None for r in results),
        first_token_ms=round(first_token) if first_token is not None else None,
        tokens_per_second=round(speed, 1) if speed is not None else None,
        total_ms=round(total) if total is not None else None,
    )
