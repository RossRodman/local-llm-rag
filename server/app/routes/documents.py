import asyncio
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import documents
from app.documents import Document, DocumentDetail, Passage
from app.ingest.indexer import Indexer, IndexerState

router = APIRouter(prefix="/api/documents", tags=["documents"])


class DocumentList(BaseModel):
    documents: list[Document]
    indexer: IndexerState


class PassagePage(BaseModel):
    total: int
    passages: list[Passage]


@router.get("")
async def list_documents(request: Request) -> DocumentList:
    """Every PDF in the folder, with how it was indexed, and what the indexer is doing."""
    state = request.app.state
    return DocumentList(
        documents=await documents.list_documents(state.db.pool),
        indexer=state.indexer.state(),
    )


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
async def sync(request: Request) -> IndexerState:
    """Check the folder now instead of waiting for the next scheduled check."""
    indexer: Indexer = request.app.state.indexer
    indexer.request_sync()
    return indexer.state()


async def _document_or_404(request: Request, document_id: int) -> DocumentDetail:
    document = await documents.get_document(request.app.state.db.pool, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return document


@router.get("/{document_id}")
async def get_document(request: Request, document_id: int) -> DocumentDetail:
    return await _document_or_404(request, document_id)


@router.get("/{document_id}/passages")
async def list_passages(
    request: Request,
    document_id: int,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
) -> PassagePage:
    """The passages the model reads, in order, with their pages."""
    document = await _document_or_404(request, document_id)
    passages = await documents.list_passages(
        request.app.state.db.pool, document_id, offset=offset, limit=limit
    )
    return PassagePage(total=document.chunk_count, passages=passages)


@router.get("/{document_id}/file", response_class=FileResponse)
async def get_file(request: Request, document_id: int) -> FileResponse:
    """The PDF itself, shown in the browser (add #page=N to open a page)."""
    document = await _document_or_404(request, document_id)
    path = await asyncio.to_thread(
        _file_in_folder, Path(request.app.state.settings.documents_dir), document.path
    )
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The file is no longer in the folder")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
        content_disposition_type="inline",
    )


def _file_in_folder(folder: Path, relative: str) -> Path | None:
    """The file, if it still exists. The path comes from the index, but nothing
    outside the folder is ever served."""
    root = folder.resolve()
    path = (root / relative).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None
