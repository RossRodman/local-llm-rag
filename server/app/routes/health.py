import time

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()

_STARTED = time.monotonic()


class Health(BaseModel):
    status: str
    uptime: int


@router.get("/health")
async def health() -> Health:
    """Liveness: the server is up. It does not wait on Postgres or Ollama."""
    return Health(status="ok", uptime=int(time.monotonic() - _STARTED))
