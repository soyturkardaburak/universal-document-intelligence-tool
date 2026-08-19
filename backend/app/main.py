from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.documents import router as documents_router
from app.api.intelligence import router as intelligence_router
from app.api.system import router as system_router
from app.config import get_settings
from app.state import AppState


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.container = AppState()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Upload PDFs, DOCX, spreadsheets, and text, then summarize, extract, "
            "classify, answer questions, pull tables, emit structured JSON, or compare documents. "
            "Authenticate with the `X-API-Key` header."
        ),
        lifespan=lifespan,
        contact={"name": "Universal Document Intelligence Tool"},
        license_info={"name": "MIT"},
        openapi_tags=[
            {"name": "system", "description": "Health and capability discovery"},
            {"name": "documents", "description": "Upload, list, fetch, and delete documents"},
            {"name": "intelligence", "description": "AI and heuristic analysis operations"},
        ],
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(system_router)
    app.include_router(documents_router, prefix="/v1")
    app.include_router(intelligence_router, prefix="/v1")

    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        def spa_index():
            return FileResponse(frontend_dist / "index.html")

    return app


app = create_app()
