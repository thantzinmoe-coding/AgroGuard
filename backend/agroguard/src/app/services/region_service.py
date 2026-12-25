from __future__ import annotations

from app.models.region import Region
from app.repositories.region_repo import RegionRepository


class RegionService:
    def __init__(self, region_repo: RegionRepository) -> None:
        self.region_repo = region_repo

    async def list_regions(self) -> list[Region]:
        return await self.region_repo.list_all_ordered()
