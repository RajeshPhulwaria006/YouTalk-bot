from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from ..schemas import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=HealthResponse)
def liveness() -> HealthResponse:
    """Process liveness check with no external dependency calls."""
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def readiness(request: Request) -> HealthResponse | JSONResponse:
    """Check required runtime dependencies without exposing credentials."""
    checks: dict[str, str] = {}
    ready = True

    if getattr(request.app.state, "graph", None) is not None:
        checks["graph"] = "ok"
    else:
        checks["graph"] = "unavailable"
        ready = False

    repository = getattr(request.app.state, "conversation_repo", None)
    if repository is None:
        checks["database"] = "unavailable"
        ready = False
    else:
        try:
            repository.ping()
            checks["database"] = "ok"
        except Exception:
            logger.exception("Database readiness check failed")
            checks["database"] = "unavailable"
            ready = False

    body = HealthResponse(status="ok" if ready else "degraded", checks=checks)
    if not ready:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=body.model_dump(),
        )
    return body
