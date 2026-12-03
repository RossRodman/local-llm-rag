import pytest
from pydantic import ValidationError

from tests.conftest import make_settings


def test_defaults() -> None:
    settings = make_settings()

    assert settings.chat_model == "llama3.2:3b"
    assert settings.embed_model == "nomic-embed-text"
    assert settings.ollama_url == "http://localhost:11434"


def test_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHAT_MODEL", "qwen3:8b")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama:11434/")

    settings = make_settings()

    assert settings.chat_model == "qwen3:8b"
    assert settings.ollama_url == "http://ollama:11434"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("database_url", "mysql://localhost/rag"),
        ("ollama_url", "ollama:11434"),
        ("chat_model", ""),
        ("log_level", "verbose"),
    ],
)
def test_rejects_bad_values(field: str, value: str) -> None:
    with pytest.raises(ValidationError, match=field):
        make_settings(**{field: value})
