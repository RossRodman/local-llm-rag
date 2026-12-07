import json

import httpx
import pytest

from app.ollama import (
    ChatChunk,
    ChatMessage,
    ChatStats,
    ModelInfo,
    Ollama,
    OllamaError,
    model_ref,
)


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


async def test_list_models() -> None:
    tags = {
        "models": [
            {
                "name": "qwen2.5:7b",
                "size": 4_683_087_332,
                "details": {
                    "family": "qwen2",
                    "parameter_size": "7.6B",
                    "quantization_level": "Q4_K_M",
                },
                "capabilities": ["completion", "tools"],
            },
            {
                "name": "nomic-embed-text:latest",
                "size": 274_302_450,
                "details": {"family": "nomic-bert", "parameter_size": "137M"},
                "capabilities": ["embedding"],
            },
            # An older Ollama: no capabilities, so the family decides.
            {"name": "mxbai-embed-large", "details": {"family": "bert"}},
            {"name": "llama3.2:3b", "details": {"family": "llama"}},
        ]
    }
    ollama = ollama_answering(httpx.MockTransport(lambda _: httpx.Response(200, json=tags)))

    models = await ollama.list_models()

    assert [model.name for model in models] == [
        "llama3.2:3b",
        "mxbai-embed-large:latest",
        "nomic-embed-text:latest",
        "qwen2.5:7b",
    ]
    assert [model.chats for model in models] == [True, False, False, True]
    assert models[3] == ModelInfo(
        name="qwen2.5:7b",
        family="qwen2",
        parameter_size="7.6B",
        quantization="Q4_K_M",
        size_bytes=4_683_087_332,
        capabilities=frozenset({"completion", "tools"}),
    )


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


def ndjson(*lines: dict[str, object]) -> bytes:
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)


async def collect(ollama: Ollama) -> list[ChatChunk]:
    return [
        chunk
        async for chunk in ollama.chat(
            "llama3.2:3b",
            [ChatMessage("user", "Hi?")],
            context_tokens=8192,
            temperature=0.1,
            max_tokens=1024,
        )
    ]


async def test_chat_streams_the_answer() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body == {
            "model": "llama3.2:3b",
            "messages": [{"role": "user", "content": "Hi?"}],
            "stream": True,
            "options": {"num_ctx": 8192, "temperature": 0.1, "num_predict": 1024},
        }
        return httpx.Response(
            200,
            content=ndjson(
                {"message": {"role": "assistant", "content": "Hel"}, "done": False},
                {"message": {"role": "assistant", "content": "lo."}, "done": False},
                {
                    "message": {"role": "assistant", "content": ""},
                    "done": True,
                    "prompt_eval_count": 40,
                    "prompt_eval_duration": 500_000_000,
                    "eval_count": 2,
                    "eval_duration": 100_000_000,
                    "load_duration": 2_000_000_000,
                },
            ),
        )

    chunks = await collect(ollama_answering(httpx.MockTransport(handler)))

    assert "".join(chunk.text for chunk in chunks) == "Hello."
    assert [chunk.stats for chunk in chunks[:-1]] == [None, None]
    assert chunks[-1].stats == ChatStats(
        prompt_tokens=40,
        answer_tokens=2,
        prompt_seconds=0.5,
        answer_seconds=0.1,
        load_seconds=2.0,
    )


async def test_chat_stopped_at_the_length_limit() -> None:
    response = httpx.Response(
        200,
        content=ndjson(
            {"message": {"content": "again and again"}, "done": False},
            {"message": {"content": ""}, "done": True, "done_reason": "length", "eval_count": 1024},
        ),
    )

    chunks = await collect(ollama_answering(httpx.MockTransport(lambda _: response)))

    assert chunks[-1].stats is not None
    assert chunks[-1].stats.cut_off is True


async def test_chat_model_missing() -> None:
    response = httpx.Response(404, json={"error": "model 'llama3.2:3b' not found"})
    ollama = ollama_answering(httpx.MockTransport(lambda _: response))

    with pytest.raises(OllamaError, match=r"^Ollama: model 'llama3.2:3b' not found$"):
        await collect(ollama)


async def test_chat_error_in_the_middle_of_the_stream() -> None:
    content = ndjson({"message": {"content": "Hel"}, "done": False}, {"error": "out of memory"})
    ollama = ollama_answering(httpx.MockTransport(lambda _: httpx.Response(200, content=content)))

    with pytest.raises(OllamaError, match="out of memory"):
        await collect(ollama)


async def test_chat_garbage() -> None:
    content = b"not json\n"
    ollama = ollama_answering(httpx.MockTransport(lambda _: httpx.Response(200, content=content)))

    with pytest.raises(OllamaError, match="not JSON"):
        await collect(ollama)


async def test_chat_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(OllamaError, match="unreachable"):
        await collect(ollama_answering(httpx.MockTransport(handler)))
