"""Liveness and readiness probes (/health/live, /health/ready, and /health)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.database import check_database_ready
from app.core.mongo import check_mongo_ready

router = APIRouter(tags=["health"])


@router.get("/health", include_in_schema=False)
async def health_compat() -> dict[str, str]:
    """Backward-compatible liveness endpoint used by Railway and deploy/proxy.py."""
    return {"status": "ok"}


@router.get("/health/live", summary="Process liveness probe")
async def liveness() -> dict[str, str]:
    """Confirms the FastAPI process is alive without touching external dependencies."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Dependency readiness probe")
async def readiness() -> JSONResponse:
    """Checks PostgreSQL and MongoDB reachability before routing traffic."""
    (pg_ok, pg_status), (mongo_ok, mongo_status) = await asyncio.gather(
        check_database_ready(),
        check_mongo_ready(),
    )
    ready = pg_ok and mongo_ok
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "ready" if ready else "degraded",
            "checks": {
                "postgres": pg_status,
                "mongo": mongo_status,
            },
        },
    )
