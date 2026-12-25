from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, Form, Header, UploadFile

from app.api.dependencies import InferenceServiceDep
from app.schemas.predict import PredictionResponse

router = APIRouter()


@router.get("/groups")
async def list_groups(service: InferenceServiceDep) -> dict[str, list[dict[str, Any]]]:
    """Which plant groups have a trained model and which crops each one can diagnose."""
    return {"groups": service.list_groups()}


@router.post("/predict", response_model=PredictionResponse)
async def predict_disease_endpoint(
    service: InferenceServiceDep,
    file: Annotated[UploadFile, File(...)],
    group_id: Annotated[str, Form()] = "Group_3_Beverage_Sugar_Root_Crops",
    crop_name: Annotated[str, Form()] = "",
    language: Annotated[str, Form()] = "",
    accept_language: Annotated[str, Header()] = "en",
) -> PredictionResponse:
    image_bytes = await file.read()
    selected_lang = (language.strip() or accept_language.strip() or "en").lower()
    return await service.analyze_plant_image(
        image_bytes=image_bytes,
        content_type=file.content_type,
        group_id=group_id,
        crop_name=crop_name,
        language=selected_lang,
    )
