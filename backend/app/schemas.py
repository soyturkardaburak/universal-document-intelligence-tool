from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    llm_enabled: bool
    model: str | None = None


class CapabilitiesResponse(BaseModel):
    llm_enabled: bool
    model: str | None
    max_upload_mb: int
    supported_formats: list[str]
    operations: list[str]
    engines: list[str]


class DocumentMeta(BaseModel):
    id: str
    filename: str
    content_type: str
    extension: str
    size_bytes: int
    sha256: str
    page_count: int
    word_count: int
    char_count: int
    language: str
    status: str
    created_at: datetime


class DocumentDetail(DocumentMeta):
    preview: str
    table_count: int


class DocumentListResponse(BaseModel):
    items: list[DocumentMeta]
    total: int


class DocumentTextResponse(BaseModel):
    id: str
    filename: str
    text: str
    word_count: int


class Envelope(BaseModel):
    data: Any
    meta: dict[str, Any]


class SummarizeRequest(BaseModel):
    style: Literal["brief", "detailed", "executive", "bullets"] = "brief"
    max_points: int = Field(default=8, ge=3, le=20)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=12)


class StructuredRequest(BaseModel):
    instruction: str = Field(
        default="Extract the most important facts from this document.",
        max_length=4000,
    )
    json_schema: dict[str, Any] = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "document_type": {"type": "string"},
                "parties": {"type": "array", "items": {"type": "string"}},
                "dates": {"type": "array", "items": {"type": "string"}},
                "amounts": {"type": "array", "items": {"type": "string"}},
                "key_facts": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title", "document_type", "key_facts"],
        }
    )


class CompareRequest(BaseModel):
    left_id: str
    right_id: str
    focus: str = Field(
        default="Highlight agreements, contradictions, unique clauses, and risk deltas.",
        max_length=2000,
    )


class AnalyzeRequest(BaseModel):
    operations: list[
        Literal["summarize", "extract", "classify", "tables", "structured"]
    ] = Field(default_factory=lambda: ["summarize", "extract", "classify"])
    style: Literal["brief", "detailed", "executive", "bullets"] = "brief"
    json_schema: dict[str, Any] | None = None
