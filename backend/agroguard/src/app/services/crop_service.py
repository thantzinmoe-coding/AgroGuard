from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.repositories.crop_repo import CropRepository
from app.repositories.field_repo import FieldRepository
from app.schemas.crop_profile import (
    CropProfileResponse,
    CropRequirementResponse,
    CropSuitabilityRequest,
    CropSuitabilityResponse,
)
from app.services.suitability import score_suitability


class CropService:
    def __init__(self, crop_repo: CropRepository, field_repo: FieldRepository) -> None:
        self.crop_repo = crop_repo
        self.field_repo = field_repo

    async def list_profiles(self) -> list[CropProfileResponse]:
        profiles = await self.crop_repo.list_all_with_requirements()
        return [
            CropProfileResponse(
                id=p.id,
                name=p.name,
                description=p.description,
                source=p.source,
                requirements=[
                    CropRequirementResponse(
                        id=r.id,
                        factor=r.factor,
                        min_value=r.min_value,
                        max_value=r.max_value,
                        unit=r.unit,
                        criticality=r.criticality,
                    )
                    for r in p.requirements
                ],
            )
            for p in profiles
        ]

    async def evaluate_suitability(
        self, request: CropSuitabilityRequest
    ) -> CropSuitabilityResponse:
        crop_profile = await self.crop_repo.get_by_id(request.crop_profile_id)
        if not crop_profile:
            raise NotFoundError("Crop profile not found")

        requirements = await self.crop_repo.list_requirements(crop_profile.id)
        context = await self.field_repo.get_latest_context_snapshot(request.field_id)
        return score_suitability(crop_profile, requirements, context)
