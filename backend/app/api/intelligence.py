from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.security import require_api_key
from app.models import Document
from app.schemas import AnalyzeRequest, AskRequest, CompareRequest, StructuredRequest, SummarizeRequest
from app.services import intelligence

router = APIRouter(tags=["intelligence"], dependencies=[Depends(require_api_key)])


def _load_text(request: Request, document_id: str) -> tuple[str, str, str, dict]:
    db = request.app.state.container.db()
    try:
        row = db.get(Document, document_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        document_pk = row.id
        filename = row.filename
        extracted = request.app.state.container.storage.read_extracted(document_id)
        text = extracted.get("text") or ""
        if not text.strip():
            raise HTTPException(status_code=422, detail="Document has no extractable text")
        return document_pk, filename, text, extracted
    finally:
        db.close()


@router.post("/documents/{document_id}/summarize")
async def summarize_document(document_id: str, request: Request, body: SummarizeRequest | None = None):
    payload = body or SummarizeRequest()
    doc_id, _, text, _ = _load_text(request, document_id)
    result = await intelligence.summarize(text, style=payload.style, max_points=payload.max_points)
    result["document_id"] = doc_id
    return result


@router.post("/documents/{document_id}/extract")
async def extract_document(document_id: str, request: Request):
    doc_id, _, text, _ = _load_text(request, document_id)
    result = await intelligence.extract_key_information(text)
    result["document_id"] = doc_id
    return result


@router.post("/documents/{document_id}/ask")
async def ask_document(document_id: str, request: Request, body: AskRequest):
    doc_id, _, text, _ = _load_text(request, document_id)
    result = await intelligence.ask(text, body.question, top_k=body.top_k)
    result["document_id"] = doc_id
    result["question"] = body.question
    return result


@router.post("/documents/{document_id}/tables")
async def extract_tables(document_id: str, request: Request):
    doc_id, _, _, extracted = _load_text(request, document_id)
    tables = extracted.get("tables") or []
    return {
        "operation": "tables",
        "engine": "parser",
        "model": "native-extractors",
        "document_id": doc_id,
        "result": {
            "table_count": len(tables),
            "tables": tables,
        },
    }


@router.post("/documents/{document_id}/classify")
async def classify_document(document_id: str, request: Request):
    doc_id, _, text, _ = _load_text(request, document_id)
    result = await intelligence.classify(text)
    result["document_id"] = doc_id
    return result


@router.post("/documents/{document_id}/structured")
async def structured_document(document_id: str, request: Request, body: StructuredRequest | None = None):
    payload = body or StructuredRequest()
    doc_id, _, text, _ = _load_text(request, document_id)
    result = await intelligence.structured(text, payload.instruction, payload.json_schema)
    result["document_id"] = doc_id
    return result


@router.post("/documents/{document_id}/analyze")
async def analyze_document(document_id: str, request: Request, body: AnalyzeRequest | None = None):
    payload = body or AnalyzeRequest()
    doc_id, filename, text, extracted = _load_text(request, document_id)
    operations = {}
    if "summarize" in payload.operations:
        operations["summarize"] = await intelligence.summarize(text, style=payload.style)
    if "extract" in payload.operations:
        operations["extract"] = await intelligence.extract_key_information(text)
    if "classify" in payload.operations:
        operations["classify"] = await intelligence.classify(text)
    if "tables" in payload.operations:
        operations["tables"] = extracted.get("tables") or []
    if "structured" in payload.operations:
        schema = payload.json_schema or StructuredRequest().json_schema
        operations["structured"] = await intelligence.structured(
            text, "Extract key facts as structured JSON.", schema
        )
    return {
        "document_id": doc_id,
        "filename": filename,
        "operations": operations,
    }


@router.post("/compare")
async def compare_documents(request: Request, body: CompareRequest):
    left_id, left_name, left_text, _ = _load_text(request, body.left_id)
    right_id, right_name, right_text, _ = _load_text(request, body.right_id)
    result = await intelligence.compare(
        left_text,
        right_text,
        left_name,
        right_name,
        body.focus,
    )
    result["left_id"] = left_id
    result["right_id"] = right_id
    return result
