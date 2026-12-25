from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status

from app.api.dependencies import HealthUpdateServiceDep
from app.schemas.health_update import (
    ConditionSource,
    HealthUpdateResponse,
    HealthUpdateUpdate,
)

router = APIRouter(tags=["health-updates"])


@router.get(
    "/health-updates",
    response_model=list[HealthUpdateResponse],
    summary="List health updates, newest first",
)
async def list_health_updates(
    service: HealthUpdateServiceDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    diseased_only: bool = Query(False, description="Only updates with a disease or problem"),
) -> list[HealthUpdateResponse]:
    return await service.list_updates(skip=skip, limit=limit, diseased_only=diseased_only)


@router.post(
    "/health-updates",
    response_model=HealthUpdateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a health update from a plant photo",
)
async def create_health_update(
    service: HealthUpdateServiceDep,
    image: Annotated[
        UploadFile, File(description="Plant or leaf photo (JPG, PNG or WEBP, max 8 MB)")
    ],
    plant_type: Annotated[str, Form()],
    health_status: Annotated[str, Form()],
    reported_by: Annotated[str, Form()],
    disease_name: Annotated[str | None, Form()] = None,
    is_diseased: Annotated[bool | None, Form()] = None,
    township: Annotated[str | None, Form()] = None,
    notes: Annotated[str | None, Form()] = None,
    latitude: Annotated[float | None, Form()] = None,
    longitude: Annotated[float | None, Form()] = None,
    consent_to_train: Annotated[bool, Form()] = False,
    soil_ph: Annotated[float | None, Form(ge=0, le=14)] = None,
    rainfall_mm: Annotated[float | None, Form(ge=0)] = None,
    temperature_c: Annotated[float | None, Form(ge=-50, le=70)] = None,
    conditions_source: Annotated[ConditionSource, Form()] = "manual",
    conditions_captured_at: Annotated[datetime | None, Form()] = None,
    detection_group_id: Annotated[str | None, Form()] = None,
    detection_raw_class_name: Annotated[str | None, Form()] = None,
    detection_confidence: Annotated[float | None, Form()] = None,
    detection_severity: Annotated[str | None, Form()] = None,
    detection_affected_area: Annotated[str | None, Form()] = None,
) -> HealthUpdateResponse:
    image_bytes = await image.read()
    return await service.create_update(
        filename=image.filename,
        content_type=image.content_type,
        image_bytes=image_bytes,
        plant_type=plant_type,
        health_status=health_status,
        reported_by=reported_by,
        disease_name=disease_name,
        is_diseased=is_diseased,
        township=township,
        notes=notes,
        latitude=latitude,
        longitude=longitude,
        consent_to_train=consent_to_train,
        soil_ph=soil_ph,
        rainfall_mm=rainfall_mm,
        temperature_c=temperature_c,
        conditions_source=conditions_source,
        conditions_captured_at=conditions_captured_at,
        detection_group_id=detection_group_id,
        detection_raw_class_name=detection_raw_class_name,
        detection_confidence=detection_confidence,
        detection_severity=detection_severity,
        detection_affected_area=detection_affected_area,
    )


@router.get(
    "/health-updates/{update_id}",
    response_model=HealthUpdateResponse,
    summary="Get a health update by ID",
)
async def get_health_update(
    update_id: str,
    service: HealthUpdateServiceDep,
) -> HealthUpdateResponse:
    return await service.get_update(update_id)


@router.put(
    "/health-updates/{update_id}",
    response_model=HealthUpdateResponse,
    summary="Edit a health update's details (the photo is kept)",
)
async def update_health_update(
    update_id: str,
    data: HealthUpdateUpdate,
    service: HealthUpdateServiceDep,
) -> HealthUpdateResponse:
    return await service.update_details(update_id, data)


@router.delete(
    "/health-updates/{update_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a health update and its stored images",
)
async def delete_health_update(
    update_id: str,
    service: HealthUpdateServiceDep,
) -> Response:
    await service.delete_update(update_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/health-updates/{update_id}/image", summary="The original uploaded photo")
async def get_health_update_image(
    update_id: str,
    service: HealthUpdateServiceDep,
) -> Response:
    content, media_type = await service.read_stored_image(update_id, "image_id")
    return Response(
        content,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.get("/health-updates/{update_id}/mask", summary="The K-means segmentation mask (PNG)")
async def get_health_update_mask(
    update_id: str,
    service: HealthUpdateServiceDep,
) -> Response:
    content, media_type = await service.read_stored_image(update_id, "mask_id")
    return Response(
        content,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=86400"},
    )
