"""Split a document's pages into passages that remember their pages.

Text is cut into sentences, and sentences are packed into passages of about
`size` characters. Each passage starts with the last sentences of the one
before (up to `overlap` characters), so an idea that crosses a boundary is
whole in at least one passage. A passage can run over a page break; it then
covers `page_start` to `page_end`.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    page_start: int
    page_end: int
    text: str


@dataclass(frozen=True)
class _Unit:
    page: int
    text: str


# The space after . ! ? or …, or after one of those and a closing quote or bracket.
_SENTENCE_END = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][\"'\u201d\u2019)\]]))\s+")


def _sentences(text: str) -> list[str]:
    parts: list[str] = []
    for paragraph in text.split("\n\n"):
        parts.extend(s.strip() for s in _SENTENCE_END.split(paragraph) if s.strip())
    return parts


def _split_long(sentence: str, size: int) -> list[str]:
    """A "sentence" longer than a passage (tables, lists) is cut at spaces."""
    if len(sentence) <= size:
        return [sentence]
    pieces: list[str] = []
    current = ""
    for word in sentence.split(" "):
        while len(word) > size:  # a single huge token, e.g. a URL or base64
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:size])
            word = word[size:]
        if current and len(current) + 1 + len(word) > size:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        pieces.append(current)
    return pieces


def _units(pages: list[str], size: int) -> list[_Unit]:
    return [
        _Unit(page=number, text=piece)
        for number, text in enumerate(pages, start=1)
        for sentence in _sentences(text)
        for piece in _split_long(sentence, size)
    ]


def _length(units: list[_Unit]) -> int:
    return sum(len(unit.text) for unit in units) + max(len(units) - 1, 0)


def chunk_pages(pages: list[str], *, size: int, overlap: int) -> list[Chunk]:
    if overlap * 2 > size:
        raise ValueError("overlap must be at most half of size")

    chunks: list[Chunk] = []
    current: list[_Unit] = []
    fresh = 0  # units in `current` that no earlier passage has

    def emit() -> None:
        chunks.append(
            Chunk(
                ordinal=len(chunks),
                page_start=current[0].page,
                page_end=current[-1].page,
                text=" ".join(unit.text for unit in current),
            )
        )

    for unit in _units(pages, size):
        if current and _length([*current, unit]) > size:
            emit()
            # Carry the tail of this passage into the next one.
            tail: list[_Unit] = []
            for previous in reversed(current):
                if _length([previous, *tail]) > overlap:
                    break
                tail.insert(0, previous)
            current, fresh = tail, 0
            # The overlap must leave room for the new sentence.
            while current and _length([*current, unit]) > size:
                current.pop(0)
        current.append(unit)
        fresh += 1

    if current and fresh:
        emit()
    return chunks
