"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import configure_logging, get_settings
from app.routes.roadmap import router as roadmap_router

logger = logging.getLogger(__name__)

_STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings)
    logger.info(
        "Starting roadmap-service | provider=%s model=%s",
        settings.llm_provider,
        settings.llm_model,
    )
    yield
    logger.info("Shutting down roadmap-service")


app = FastAPI(
    title="Roadmap Gen",
    description="Generates personalized growth roadmaps as structured graph JSON.",
    version="0.1.0",
    lifespan=lifespan,
)

# ── Routes ──────────────────────────────────────────────────────────────

app.include_router(roadmap_router)


@app.get("/", include_in_schema=False)
async def serve_client() -> FileResponse:
    return FileResponse(_STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")


@app.get("/health", tags=["system"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


# ── Error handlers ──────────────────────────────────────────────────────


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )
