"""Shared FastAPI Depends() providers for the disease detection service."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.repositories.model_repo import ModelRepository, model_repository
from app.services.inference_service import InferenceService, inference_service


def get_model_repository() -> ModelRepository:
    return model_repository


def get_inference_service() -> InferenceService:
    return inference_service


ModelRepositoryDep = Annotated[ModelRepository, Depends(get_model_repository)]
InferenceServiceDep = Annotated[InferenceService, Depends(get_inference_service)]
