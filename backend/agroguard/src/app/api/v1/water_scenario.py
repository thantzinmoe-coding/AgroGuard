from fastapi import APIRouter, status

from app.api.dependencies import WaterScenarioServiceDep
from app.schemas.water_scenario import WaterScenarioRequest, WaterScenarioResponse

router = APIRouter(tags=["water-scenarios"])


@router.post(
    "/fields/{field_id}/water-scenarios",
    response_model=WaterScenarioResponse,
    status_code=status.HTTP_200_OK,
    summary="Compare Hold/Irrigate/Dry water scenarios for a field, when supported",
)
async def water_scenarios(
    field_id: int,
    service: WaterScenarioServiceDep,
    request: WaterScenarioRequest | None = None,
) -> WaterScenarioResponse:
    return await service.get_field_scenarios(field_id, request or WaterScenarioRequest())
