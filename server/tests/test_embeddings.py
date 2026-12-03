import pytest

from app.ingest.embeddings import passage_prefix, query_prefix


@pytest.mark.parametrize("model", ["nomic-embed-text", "nomic-embed-text:v1.5"])
def test_nomic_prefixes(model: str) -> None:
    assert passage_prefix(model) == "search_document: "
    assert query_prefix(model) == "search_query: "


def test_query_only_prefix() -> None:
    assert passage_prefix("mxbai-embed-large:335m") == ""
    assert query_prefix("mxbai-embed-large:335m").startswith("Represent this sentence")


def test_unknown_model_has_none() -> None:
    assert passage_prefix("bge-m3") == query_prefix("bge-m3") == ""
