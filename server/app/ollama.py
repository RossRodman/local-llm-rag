"""A small async client for the Ollama HTTP API."""

import json
from collections.abc import AsyncGenerator, Sequence
from dataclasses import dataclass
from typing import Any

import httpx


class OllamaError(Exception):
    """Ollama is unreachable or answered with something unexpected."""


def model_ref(name: str) -> str:
    """Ollama names a model without a tag as `<name>:latest`."""
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


@dataclass(frozen=True)
class ModelInfo:
    """A downloaded model, as Ollama describes it."""

    name: str  # <name>:<tag>
    family: str | None
    parameter_size: str | None  # "3.2B"
    quantization: str | None  # "Q4_K_M"
    size_bytes: int
    # "completion" for a model that writes text, "embedding" for one that embeds.
    capabilities: frozenset[str]

    @property
    def chats(self) -> bool:
        if self.capabilities:
            return "completion" in self.capabilities
        # Older Ollama doesn't list capabilities; embedding models are BERTs.
        return "bert" not in (self.family or "") and "embed" not in self.name


@dataclass(frozen=True)
class ChatMessage:
    role: str  # system, user or assistant
    content: str


@dataclass(frozen=True)
class ChatStats:
    """What Ollama reports when an answer is complete."""

    prompt_tokens: int
    answer_tokens: int
    # Seconds spent reading the prompt and writing the answer, without the model load.
    prompt_seconds: float
    answer_seconds: float
    load_seconds: float
    # The answer stopped at the length limit, not because it was complete.
    cut_off: bool = False


@dataclass(frozen=True)
class ChatChunk:
    text: str
    stats: ChatStats | None = None  # on the last chunk only


# Reading the prompt can take a while on a CPU before the first token comes back,
# and the model may have to be loaded first.
_CHAT_TIMEOUT = httpx.Timeout(10.0, read=600.0)


class Ollama:
    def __init__(
        self,
        base_url: str,
        *,
        # Generous: a model is loaded into memory on its first request.
        timeout: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def version(self) -> str:
        body = await self._get("/api/version")
        version = body.get("version")
        if not isinstance(version, str):
            raise OllamaError("Ollama did not report its version")
        return version

    async def installed_models(self) -> set[str]:
        """The models that are downloaded, as `<name>:<tag>`."""
        return {model.name for model in await self.list_models()}

    async def list_models(self) -> list[ModelInfo]:
        """The downloaded models, by name."""
        body = await self._get("/api/tags")
        models = body.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama did not list its models")
        found = [
            _model_info(model)
            for model in models
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        ]
        return sorted(found, key=lambda model: model.name)

    async def embed(self, model: str, inputs: list[str]) -> list[list[float]]:
        """One embedding per input, in the same order."""
        body = await self._request(
            "POST", "/api/embed", json={"model": model, "input": inputs, "truncate": True}
        )
        embeddings = body.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(inputs):
            raise OllamaError("Ollama did not return one embedding per input")
        return embeddings

    async def chat(
        self,
        model: str,
        messages: Sequence[ChatMessage],
        *,
        context_tokens: int,
        temperature: float,
        max_tokens: int,
    ) -> AsyncGenerator[ChatChunk]:
        """Stream an answer, piece by piece. The last chunk carries the stats.

        The answer stops after `max_tokens`: a small model sometimes repeats
        itself without end, and would keep the machine busy until it is stopped.

        Closing the iterator early closes the connection, which stops Ollama
        writing the rest of the answer.
        """
        payload = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "options": {
                "num_ctx": context_tokens,
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        try:
            async with self._client.stream(
                "POST", "/api/chat", json=payload, timeout=_CHAT_TIMEOUT
            ) as response:
                if response.is_error:
                    await response.aread()
                    raise OllamaError(_describe(response))
                async for line in response.aiter_lines():
                    if line.strip():
                        yield _chat_chunk(line)
        except httpx.HTTPError as error:
            raise OllamaError(f"Ollama is unreachable at {self._client.base_url}") from error

    async def _get(self, path: str) -> dict[str, Any]:
        return await self._request("GET", path)

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = await self._client.request(method, path, **kwargs)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPStatusError as error:
            raise OllamaError(_describe(error.response)) from error
        except httpx.HTTPError as error:
            raise OllamaError(f"Ollama is unreachable at {self._client.base_url}") from error
        except ValueError as error:
            raise OllamaError("Ollama sent a response that is not JSON") from error

        if not isinstance(body, dict):
            raise OllamaError("Ollama sent an unexpected response")
        return body


def _model_info(model: dict[str, Any]) -> ModelInfo:
    details = model.get("details")
    details = details if isinstance(details, dict) else {}

    def text(key: str) -> str | None:
        value = details.get(key)
        return value if isinstance(value, str) and value else None

    listed = model.get("capabilities")
    capabilities = (
        frozenset(c for c in listed if isinstance(c, str))
        if isinstance(listed, list)
        else frozenset[str]()
    )
    size = model.get("size")
    return ModelInfo(
        name=model_ref(model["name"]),
        family=text("family"),
        parameter_size=text("parameter_size"),
        quantization=text("quantization_level"),
        size_bytes=size if isinstance(size, int) else 0,
        capabilities=capabilities,
    )


def _chat_chunk(line: str) -> ChatChunk:
    try:
        body = json.loads(line)
    except ValueError as error:
        raise OllamaError("Ollama sent a response that is not JSON") from error
    if not isinstance(body, dict):
        raise OllamaError("Ollama sent an unexpected response")
    if isinstance(body.get("error"), str):
        raise OllamaError(f"Ollama: {body['error']}")

    message = body.get("message")
    text = message.get("content", "") if isinstance(message, dict) else ""
    if not isinstance(text, str):
        raise OllamaError("Ollama sent an unexpected response")
    if not body.get("done"):
        return ChatChunk(text)

    def seconds(key: str) -> float:
        value = body.get(key)
        return value / 1e9 if isinstance(value, int | float) else 0.0

    def count(key: str) -> int:
        value = body.get(key)
        return value if isinstance(value, int) else 0

    return ChatChunk(
        text,
        ChatStats(
            prompt_tokens=count("prompt_eval_count"),
            answer_tokens=count("eval_count"),
            prompt_seconds=seconds("prompt_eval_duration"),
            answer_seconds=seconds("eval_duration"),
            load_seconds=seconds("load_duration"),
            cut_off=body.get("done_reason") == "length",
        ),
    )


def _describe(response: httpx.Response) -> str:
    """Ollama's own error message when it sends one ("model 'x' not found")."""
    try:
        message = response.json().get("error")
    except (ValueError, AttributeError):
        message = None
    if isinstance(message, str) and message:
        return f"Ollama: {message}"
    return f"Ollama answered {response.status_code}"
