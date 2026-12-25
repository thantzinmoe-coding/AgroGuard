from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import get_settings, parse_cors_origins
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging

# Backward-compatible export checked by deploy proxy CORS tests.
_parse_cors_origins = parse_cors_origins


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=settings.app_description,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(health_router)
    # Supports both /api/v1/ml/predict and /ml/predict
    application.include_router(api_router, prefix="/api/v1/ml", tags=["Disease Detection (v1)"])
    application.include_router(api_router, prefix="/ml", tags=["Disease Detection"])

    return application


app = create_app()
