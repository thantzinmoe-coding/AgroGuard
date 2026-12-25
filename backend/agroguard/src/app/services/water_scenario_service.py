from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.repositories.field_repo import FieldRepository
from app.schemas.water_scenario import WaterScenarioRequest, WaterScenarioResponse
from app.services.water_scenario import get_water_scenarios


class WaterScenarioService:
    def __init__(self, field_repo: FieldRepository) -> None:
        self.field_repo = field_repo

    async def get_field_scenarios(
        self,
        field_id: int,
        request: WaterScenarioRequest,
    ) -> WaterScenarioResponse:
        field = await self.field_repo.get_by_id(field_id)
        if not field:
            raise NotFoundError("Field not found")
        return get_water_scenarios(field_id, request)
