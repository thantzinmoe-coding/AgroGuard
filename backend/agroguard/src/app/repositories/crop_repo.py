from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crop_profile import CropProfile
from app.models.crop_requirement import CropRequirement


class CropRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, crop_profile_id: int) -> CropProfile | None:
        return await self.session.get(CropProfile, crop_profile_id)

    async def get_first_with_requirements(self) -> CropProfile | None:
        result = await self.session.execute(
            select(CropProfile).options(selectinload(CropProfile.requirements)).limit(1)
        )
        return result.scalar_one_or_none()

    async def list_all_with_requirements(self) -> list[CropProfile]:
        result = await self.session.execute(
            select(CropProfile)
            .options(selectinload(CropProfile.requirements))
            .order_by(CropProfile.name)
        )
        return list(result.scalars().all())

    async def list_names(self) -> list[str]:
        result = await self.session.execute(select(CropProfile.name))
        return [row[0] for row in result.all()]

    async def list_requirements(self, crop_profile_id: int) -> list[CropRequirement]:
        result = await self.session.execute(
            select(CropRequirement).where(CropRequirement.crop_profile_id == crop_profile_id)
        )
        return list(result.scalars().all())
