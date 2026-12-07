"""Asks every question with every model, through the running API server.

The server answers exactly as it does in Folio (same search, same prompt, same
settings); Ollama is asked directly only for what the API doesn't say: how much
memory a loaded model takes, and how much of it is on the GPU.
"""

import datetime
from collections.abc import Callable, Sequence
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.bench.scoring import Question, Result, Summary, failed, score, summarize
from app.ollama import model_ref
from app.routes.ask import Answer
from app.routes.models import ModelList

# A slow CPU can take minutes for one answer.
_TIMEOUT = httpx.Timeout(10.0, read=900.0)


class BenchError(Exception):
    """The benchmark can't run: say what to fix."""


class ModelRun(BaseModel):
    model: str
    parameter_size: str | None
    quantization: str | None
    download_bytes: int
    # The first answer, which loads the model into memory first.
    cold_first_token_ms: int | None
    # The loaded model with its context window, and the share of it on the GPU.
    memory_bytes: int | None
    gpu_share: float | None
    summary: Summary
    results: list[Result]


class Bench(BaseModel):
    machine: str
    ollama: str
    date: str
    embed_model: str
    answer_passages: int
    chat_context: int
    runs: list[ModelRun]


Progress = Callable[[str, int, int, Result], None]


class Runner:
    def __init__(self, api: httpx.AsyncClient, ollama: httpx.AsyncClient) -> None:
        self._api = api
        self._ollama = ollama

    async def run(
        self,
        questions: Sequence[Question],
        *,
        machine: str,
        models: Sequence[str] = (),
        progress: Progress | None = None,
    ) -> Bench:
        listing = ModelList.model_validate(await self._get(self._api, "/api/models"))
        chat_models = {m.name: m for m in listing.models if m.chat}
        chosen = [model_ref(m) for m in models] or sorted(chat_models)
        missing = [m for m in chosen if m not in chat_models]
        if missing:
            raise BenchError(
                f"Not downloaded, or not chat models: {', '.join(missing)}. "
                f"Downloaded chat models: {', '.join(sorted(chat_models)) or 'none'}"
            )
        if not chosen:
            raise BenchError("No chat model is downloaded")
        await self._check_documents(questions)
        version = (await self._get(self._ollama, "/api/version")).get("version", "?")

        runs = []
        for model in chosen:
            await self._unload(keep=listing.embed_model)
            results = []
            for index, question in enumerate(questions):
                result = await self._ask(question, model)
                results.append(result)
                if progress:
                    progress(model, index, len(questions), result)
            memory, gpu = await self._memory(model)
            await self._unload(keep=listing.embed_model)
            info = chat_models[model]
            runs.append(
                ModelRun(
                    model=model,
                    parameter_size=info.parameter_size,
                    quantization=info.quantization,
                    download_bytes=info.size_bytes,
                    cold_first_token_ms=results[0].first_token_ms,
                    memory_bytes=memory,
                    gpu_share=gpu,
                    summary=summarize(results),
                    results=results,
                )
            )
        return Bench(
            machine=machine,
            ollama=f"Ollama {version}",
            date=datetime.date.today().isoformat(),
            embed_model=listing.embed_model,
            answer_passages=listing.answer_passages,
            chat_context=listing.chat_context,
            runs=runs,
        )

    async def _check_documents(self, questions: Sequence[Question]) -> None:
        listing = await self._get(self._api, "/api/documents")
        indexed = [d["path"] for d in listing["documents"] if d["status"] == "indexed"]
        needed = sorted({q.source for q in questions if q.source})
        missing = [
            name
            for name in needed
            if not any(path == name or path.endswith("/" + name) for path in indexed)
        ]
        if missing:
            raise BenchError(
                f"Not indexed: {', '.join(missing)}. Copy the sample PDFs into the "
                "documents folder (cp samples/*.pdf documents/) and wait for them to be indexed"
            )

    async def _ask(self, question: Question, model: str) -> Result:
        body = {"question": question.question, "model": model, "stream": False}
        try:
            response = await self._api.post("/api/ask", json=body, timeout=_TIMEOUT)
        except httpx.HTTPError as error:
            return failed(question, f"{type(error).__name__}: {error}")
        if response.status_code != 200:
            return failed(question, f"{response.status_code}: {response.text[:300]}")
        try:
            answer = Answer.model_validate(response.json())
        except (ValueError, ValidationError) as error:
            return failed(question, f"Unexpected answer: {error}")
        result = score(
            question,
            answer=answer.answer,
            sources=answer.sources,
            citations=answer.citations,
            invalid_citations=answer.invalid_citations,
            not_found=answer.not_found,
        )
        result.first_token_ms = answer.timings.first_token_ms
        result.total_ms = answer.timings.total_ms
        result.tokens_per_second = answer.timings.tokens_per_second
        return result

    async def _memory(self, model: str) -> tuple[int | None, float | None]:
        loaded = await self._get(self._ollama, "/api/ps")
        for entry in loaded.get("models", []):
            if entry.get("name") == model or entry.get("model") == model:
                size = int(entry.get("size") or 0)
                vram = int(entry.get("size_vram") or 0)
                return (size or None), (round(vram / size, 2) if size else None)
        return None, None

    async def _unload(self, *, keep: str) -> None:
        """Frees the memory of every loaded model except `keep`, so each is measured alone."""
        loaded = await self._get(self._ollama, "/api/ps")
        for entry in loaded.get("models", []):
            name = entry.get("name") or entry.get("model")
            if name and name != keep:
                await self._ollama.post(
                    "/api/generate", json={"model": name, "keep_alive": 0}, timeout=_TIMEOUT
                )

    @staticmethod
    async def _get(client: httpx.AsyncClient, path: str) -> dict[str, Any]:
        try:
            response = await client.get(path)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise BenchError(f"{client.base_url}{path}: {error}") from error
        data: dict[str, Any] = response.json()
        return data
