from fastapi import APIRouter, status

from app.api.dependencies import WaterForecastServiceDep
from app.schemas.water_forecast import WaterForecastResponse

router = APIRouter(tags=["water-forecast"])


@router.get(
    "/fields/{field_id}/water-forecast",
    response_model=WaterForecastResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a soil-moisture baseline forecast for a field, when enough history exists",
)
async def water_forecast(
    field_id: int,
    service: WaterForecastServiceDep,
) -> WaterForecastResponse:
    return await service.get_field_water_forecast(field_id)
