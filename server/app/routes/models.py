from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel

from app.ollama import ModelInfo, Ollama, OllamaError, model_ref

router = APIRouter(prefix="/api", tags=["models"])


class InstalledModel(BaseModel):
    name: str
    family: str | None
    parameter_size: str | None
    quantization: str | None
    size_bytes: int
    chat: bool


class ModelList(BaseModel):
    chat_model: str
    embed_model: str
    # How each question is answered: the passages the model reads, and the
    # context window it reads them in (tokens).
    answer_passages: int
    chat_context: int
    models: list[InstalledModel]


def installed(model: ModelInfo) -> InstalledModel:
    return InstalledModel(
        name=model.name,
        family=model.family,
        parameter_size=model.parameter_size,
        quantization=model.quantization,
        size_bytes=model.size_bytes,
        chat=model.chats,
    )


@router.get("/models")
async def list_models(request: Request) -> ModelList:
    """The models downloaded into Ollama. Any chat model among them can answer."""
    ollama: Ollama = request.app.state.ollama
    settings = request.app.state.settings
    try:
        models = await ollama.list_models()
    except OllamaError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error
    return ModelList(
        chat_model=model_ref(settings.chat_model),
        embed_model=model_ref(settings.embed_model),
        answer_passages=settings.answer_passages,
        chat_context=settings.chat_context,
        models=[installed(model) for model in models],
    )


async def chat_model_or_422(ollama: Ollama, name: str) -> str:
    """The model as Ollama names it, if it is downloaded and writes text."""
    ref = model_ref(name)
    try:
        models = {model.name: model for model in await ollama.list_models()}
    except OllamaError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error
    model = models.get(ref)
    if model is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"The model {ref} isn't downloaded"
        )
    if not model.chats:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"{ref} is an embedding model; it can't write answers",
        )
    return ref
