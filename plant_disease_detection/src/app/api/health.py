"""Liveness and readiness probes for the 5-Group Disease Detection service."""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.api.dependencies import ModelRepositoryDep

router = APIRouter(tags=["health"])


@router.get("/health", include_in_schema=False)
@router.get("/api/v1/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "AgroGuard 5-Group Disease Detection API"}


@router.get("/health/live", summary="Process liveness probe")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", summary="Model weights readiness probe")
async def readiness(model_repo: ModelRepositoryDep) -> JSONResponse:
    groups = model_repo.describe_groups()
    available = sum(1 for g in groups if g["available"])
    ready = available > 0
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "ready" if ready else "degraded",
            "available_groups": available,
            "total_groups": len(groups),
        },
    )
