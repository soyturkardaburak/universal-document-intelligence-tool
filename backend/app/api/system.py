from fastapi import APIRouter

from app.config import get_settings
from app.schemas import CapabilitiesResponse, HealthResponse
from app.services.parser import SUPPORTED_EXTENSIONS

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        llm_enabled=settings.llm_enabled,
        model=settings.openai_model if settings.llm_enabled else None,
    )


@router.get("/v1/capabilities", response_model=CapabilitiesResponse)
def capabilities() -> CapabilitiesResponse:
    settings = get_settings()
    return CapabilitiesResponse(
        llm_enabled=settings.llm_enabled,
        model=settings.openai_model if settings.llm_enabled else None,
        max_upload_mb=settings.max_upload_mb,
        supported_formats=sorted(SUPPORTED_EXTENSIONS),
        operations=[
            "summarize",
            "extract",
            "ask",
            "tables",
            "classify",
            "structured",
            "compare",
            "analyze",
        ],
        engines=["llm", "heuristic", "parser"],
    )
