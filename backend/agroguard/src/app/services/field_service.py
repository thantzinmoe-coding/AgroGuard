from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.repositories.crop_repo import CropRepository
from app.repositories.field_repo import FieldRepository
from app.schemas.field import (
    FieldContextResponse,
    FieldResponse,
    SelectFieldRequest,
    SelectFieldResponse,
)


class FieldService:
    def __init__(self, field_repo: FieldRepository, crop_repo: CropRepository) -> None:
        self.field_repo = field_repo
        self.crop_repo = crop_repo

    async def select_field(self, request: SelectFieldRequest) -> SelectFieldResponse:
        field = await self.field_repo.get_by_id(request.field_id)
        if not field:
            raise NotFoundError("Field not found")

        context = await self.field_repo.get_latest_context_snapshot(field.id)
        crop_names = await self.crop_repo.list_names()

        return SelectFieldResponse(
            field=FieldResponse(
                id=field.id,
                name=field.name,
                latitude=field.latitude,
                longitude=field.longitude,
                region_code=field.region_code,
                created_at=field.created_at,
            ),
            context=FieldContextResponse(
                soil_moisture=context.soil_moisture if context else None,
                ph=context.ph if context else None,
                temperature=context.temperature if context else None,
                humidity=context.humidity if context else None,
                light=context.light if context else None,
                rainfall=context.rainfall if context else None,
                captured_at=context.captured_at if context else None,
            ),
            available_crops=crop_names,
        )
