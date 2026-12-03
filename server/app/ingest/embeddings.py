"""Some embedding models are trained with a prefix that says what the text is for."""

# model name (without the tag) -> (prefix for passages, prefix for questions)
_PREFIXES: dict[str, tuple[str, str]] = {
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "mxbai-embed-large": ("", "Represent this sentence for searching relevant passages: "),
    "snowflake-arctic-embed": ("", "Represent this sentence for searching relevant passages: "),
    "snowflake-arctic-embed2": ("", "query: "),
}


def _family(model: str) -> str:
    return model.rsplit("/", 1)[-1].split(":", 1)[0]


def passage_prefix(model: str) -> str:
    return _PREFIXES.get(_family(model), ("", ""))[0]


def query_prefix(model: str) -> str:
    return _PREFIXES.get(_family(model), ("", ""))[1]
