from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.region import Region


class RegionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_all_ordered(self) -> list[Region]:
        result = await self.session.execute(select(Region).order_by(Region.name_en))
        return list(result.scalars().all())
