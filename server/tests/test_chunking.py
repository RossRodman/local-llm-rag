import itertools

import pytest

from app.ingest.chunking import Chunk, chunk_pages


def sentence(n: int, words: int = 12) -> str:
    return f"Sentence {n} " + " ".join(["word"] * (words - 2)) + "."


def test_short_document_is_one_passage() -> None:
    chunks = chunk_pages(["One. Two.", "Three."], size=500, overlap=100)

    assert chunks == [Chunk(ordinal=0, page_start=1, page_end=2, text="One. Two. Three.")]


def test_empty_pages_keep_page_numbers() -> None:
    chunks = chunk_pages(["", "", "Only page three has text."], size=500, overlap=100)

    assert [(c.page_start, c.page_end) for c in chunks] == [(3, 3)]


def test_no_text_no_passages() -> None:
    assert chunk_pages(["", ""], size=500, overlap=100) == []


def test_passages_stay_within_size_and_overlap() -> None:
    pages = [" ".join(sentence(page * 100 + n) for n in range(20)) for page in range(3)]

    chunks = chunk_pages(pages, size=400, overlap=120)

    assert len(chunks) > 5
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))
    assert all(len(c.text) <= 400 for c in chunks)
    for previous, current in itertools.pairwise(chunks):
        # Each passage starts with the end of the one before.
        first_sentence = current.text.split(". ")[0] + "."
        assert first_sentence in previous.text
        assert current.page_start >= previous.page_start


def test_every_sentence_is_kept() -> None:
    sentences = [sentence(n) for n in range(60)]
    pages = [" ".join(sentences[:30]), " ".join(sentences[30:])]

    text = " ".join(c.text for c in chunk_pages(pages, size=300, overlap=0))

    assert text == " ".join(sentences)


def test_passage_across_a_page_break() -> None:
    pages = [sentence(1) + " " + sentence(2), sentence(3)]

    chunks = chunk_pages(pages, size=1000, overlap=0)

    assert [(c.page_start, c.page_end) for c in chunks] == [(1, 2)]


def test_long_sentence_is_cut_at_spaces() -> None:
    long = " ".join(f"cell{n}" for n in range(200))  # a table row without full stops

    chunks = chunk_pages([long], size=250, overlap=50)

    assert all(len(c.text) <= 250 for c in chunks)
    words = " ".join(c.text for c in chunks).split()
    assert set(words) == {f"cell{n}" for n in range(200)}


def test_huge_token_is_cut() -> None:
    chunks = chunk_pages(["x" * 1000], size=300, overlap=0)

    assert [len(c.text) for c in chunks] == [300, 300, 300, 100]


def test_sentence_ends_with_quotes_and_other_scripts() -> None:
    chunks = chunk_pages(['He said "stop." Then left! Чи так? Так…'], size=10, overlap=0)

    assert [c.text for c in chunks] == ["He said", '"stop."', "Then left!", "Чи так?", "Так…"]


def test_overlap_must_be_at_most_half() -> None:
    with pytest.raises(ValueError, match="at most half"):
        chunk_pages(["x"], size=100, overlap=60)
