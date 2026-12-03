import json

import httpx
import pytest

from app.ollama import Ollama, OllamaError, model_ref


def ollama_answering(handler: httpx.MockTransport) -> Ollama:
    return Ollama("http://ollama:11434", transport=handler)


@pytest.mark.parametrize(
    ("name", "ref"),
    [
        ("nomic-embed-text", "nomic-embed-text:latest"),
        ("llama3.2:3b", "llama3.2:3b"),
        ("registry.local:5000/team/model", "registry.local:5000/team/model:latest"),
        ("registry.local:5000/team/model:q4", "registry.local:5000/team/model:q4"),
    ],
)
def test_model_ref(name: str, ref: str) -> None:
    assert model_ref(name) == ref


async def test_version_and_models() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.13.0"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "llama3.2:3b"}, {"name": "nomic-embed-text"}, {}]},
            )
        return httpx.Response(404)

    ollama = ollama_answering(httpx.MockTransport(handler))

    assert await ollama.version() == "0.13.0"
    assert await ollama.installed_models() == {"llama3.2:3b", "nomic-embed-text:latest"}
    await ollama.aclose()


async def test_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    ollama = ollama_answering(httpx.MockTransport(handler))

    with pytest.raises(OllamaError, match="unreachable"):
        await ollama.version()


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(500), "answered 500"),
        (httpx.Response(200, text="<html>"), "not JSON"),
        (httpx.Response(200, json=["x"]), "unexpected"),
        (httpx.Response(200, json={}), "did not list"),
    ],
)
async def test_bad_answers(response: httpx.Response, message: str) -> None:
    ollama = ollama_answering(httpx.MockTransport(lambda _: response))

    with pytest.raises(OllamaError, match=message):
        await ollama.installed_models()


async def test_embed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        body = json.loads(request.content)
        assert body == {"model": "nomic-embed-text", "input": ["a", "b"], "truncate": True}
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    ollama = ollama_answering(httpx.MockTransport(handler))

    assert await ollama.embed("nomic-embed-text", ["a", "b"]) == [[0.1, 0.2], [0.3, 0.4]]


async def test_embed_passes_on_ollamas_message() -> None:
    response = httpx.Response(404, json={"error": "model 'nomic-embed-text' not found"})
    ollama = ollama_answering(httpx.MockTransport(lambda _: response))

    with pytest.raises(OllamaError, match="Ollama: model 'nomic-embed-text' not found"):
        await ollama.embed("nomic-embed-text", ["a"])


async def test_embed_count_must_match() -> None:
    response = httpx.Response(200, json={"embeddings": [[0.1]]})
    ollama = ollama_answering(httpx.MockTransport(lambda _: response))

    with pytest.raises(OllamaError, match="one embedding per input"):
        await ollama.embed("nomic-embed-text", ["a", "b"])
