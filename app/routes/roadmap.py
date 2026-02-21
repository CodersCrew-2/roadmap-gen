"""Roadmap generation endpoints."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.engine.engine import RoadmapEngine
from app.schemas import RoadmapRequest, RoadmapResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["roadmaps"])

_engine: RoadmapEngine | None = None


def get_engine() -> RoadmapEngine:
    global _engine
    if _engine is None:
        _engine = RoadmapEngine()
    return _engine


@router.post(
    "/roadmaps",
    response_model=RoadmapResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate a personalized growth roadmap",
)
async def create_roadmap(body: RoadmapRequest) -> RoadmapResponse:
    """Accept a profile and return a structured roadmap graph."""
    try:
        graph = await get_engine().generate(body.profile)
        return RoadmapResponse(graph=graph)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        )
    except RuntimeError as exc:
        logger.exception("Roadmap generation failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Unexpected error during roadmap generation")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@router.post(
    "/roadmaps/stream",
    summary="Generate a roadmap with streaming progress events (SSE)",
)
async def create_roadmap_stream(body: RoadmapRequest) -> StreamingResponse:
    """Stream progress events as the pipeline runs, then the final result."""

    async def _event_generator():
        try:
            async for event in get_engine().generate_stream(body.profile):
                yield f"event: {event['event']}\ndata: {json.dumps(event)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except ValueError as exc:
            payload = json.dumps({"event": "error", "message": str(exc)})
            yield f"event: error\ndata: {payload}\n\n"
        except Exception as exc:
            logger.exception("Stream error")
            payload = json.dumps({"event": "error", "message": "Internal server error"})
            yield f"event: error\ndata: {payload}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
