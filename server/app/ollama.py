"""A small async client for the Ollama HTTP API."""

from typing import Any

import httpx


class OllamaError(Exception):
    """Ollama is unreachable or answered with something unexpected."""


def model_ref(name: str) -> str:
    """Ollama names a model without a tag as `<name>:latest`."""
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


class Ollama:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 10.0,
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
        body = await self._get("/api/tags")
        models = body.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama did not list its models")
        return {
            model_ref(model["name"])
            for model in models
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        }

    async def _get(self, path: str) -> dict[str, Any]:
        try:
            response = await self._client.get(path)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPStatusError as error:
            raise OllamaError(f"Ollama answered {error.response.status_code}") from error
        except httpx.HTTPError as error:
            raise OllamaError(f"Ollama is unreachable at {self._client.base_url}") from error
        except ValueError as error:
            raise OllamaError("Ollama sent a response that is not JSON") from error

        if not isinstance(body, dict):
            raise OllamaError("Ollama sent an unexpected response")
        return body
