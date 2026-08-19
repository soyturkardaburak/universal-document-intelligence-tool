from __future__ import annotations

from uuid import uuid4

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select

from app.config import get_settings
from app.core.security import require_api_key
from app.models import Document
from app.schemas import DocumentDetail, DocumentListResponse, DocumentMeta, DocumentTextResponse
from app.services.parser import CONTENT_TYPES, SUPPORTED_EXTENSIONS, detect_language, parse_bytes, sha256_bytes

router = APIRouter(prefix="/documents", tags=["documents"], dependencies=[Depends(require_api_key)])


def _meta(row: Document) -> DocumentMeta:
    return DocumentMeta.model_validate(row, from_attributes=True)


@router.post("", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
async def upload_document(request: Request, file: UploadFile = File(...)) -> DocumentDetail:
    settings = get_settings()
    filename = file.filename or "untitled.txt"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    try:
        parsed = parse_bytes(filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Failed to parse document: {exc}") from exc

    extension = Path(filename).suffix.lower()
    document_id = str(uuid4())
    storage = request.app.state.container.storage
    original = storage.original_path(document_id, extension)
    original.write_bytes(data)
    storage.write_extracted(
        document_id,
        {
            "text": parsed.text,
            "tables": parsed.tables,
            "pages": parsed.pages,
            "extra": parsed.extra,
        },
    )

    row = Document(
        id=document_id,
        filename=filename,
        content_type=file.content_type or CONTENT_TYPES.get(extension, "application/octet-stream"),
        extension=extension,
        size_bytes=len(data),
        sha256=sha256_bytes(data),
        page_count=parsed.page_count,
        word_count=len(parsed.text.split()),
        char_count=len(parsed.text),
        language=detect_language(parsed.text),
        status="ready",
    )
    db = request.app.state.container.db()
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
        meta = _meta(row)
    finally:
        db.close()

    return DocumentDetail(
        **meta.model_dump(),
        preview=parsed.text[:600],
        table_count=len(parsed.tables),
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(request: Request) -> DocumentListResponse:
    db = request.app.state.container.db()
    try:
        rows = list(db.scalars(select(Document).order_by(Document.created_at.desc())).all())
        items = [_meta(row) for row in rows]
        return DocumentListResponse(items=items, total=len(items))
    finally:
        db.close()


def _get_or_404(request: Request, document_id: str) -> DocumentMeta:
    db = request.app.state.container.db()
    try:
        row = db.get(Document, document_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        return _meta(row)
    finally:
        db.close()


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str, request: Request) -> DocumentDetail:
    row = _get_or_404(request, document_id)
    extracted = request.app.state.container.storage.read_extracted(document_id)
    return DocumentDetail(
        **row.model_dump(),
        preview=(extracted.get("text") or "")[:600],
        table_count=len(extracted.get("tables") or []),
    )


@router.get("/{document_id}/text", response_model=DocumentTextResponse)
def get_document_text(document_id: str, request: Request) -> DocumentTextResponse:
    row = _get_or_404(request, document_id)
    extracted = request.app.state.container.storage.read_extracted(document_id)
    return DocumentTextResponse(
        id=row.id,
        filename=row.filename,
        text=extracted.get("text") or "",
        word_count=row.word_count,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, request: Request) -> Response:
    db = request.app.state.container.db()
    try:
        row = db.get(Document, document_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        db.delete(row)
        db.commit()
    finally:
        db.close()
    request.app.state.container.storage.delete(document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/formats/supported")
def supported_formats() -> dict:
    return {"formats": sorted(SUPPORTED_EXTENSIONS)}
