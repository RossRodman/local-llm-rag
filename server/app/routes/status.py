from fastapi import APIRouter, Request

from app.status import Status, collect_status

router = APIRouter(prefix="/api")


@router.get("/status")
async def status(request: Request) -> Status:
    """Readiness of each part: Postgres with pgvector, Ollama, and the two models."""
    state = request.app.state
    return await collect_status(
        state.db,
        state.ollama,
        chat_model=state.settings.chat_model,
        embed_model=state.settings.embed_model,
    )
