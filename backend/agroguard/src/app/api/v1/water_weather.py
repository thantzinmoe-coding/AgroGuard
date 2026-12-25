from datetime import date

from fastapi import APIRouter, status

from app.api.dependencies import (
    StatelessWaterWeatherServiceDep,
    WaterWeatherServiceDep,
)
from app.schemas.water_weather import (
    WaterWeatherByLocationRequest,
    WaterWeatherResponse,
    WaterWeatherSummaryResponse,
)

router = APIRouter(tags=["water-weather"])


@router.get(
    "/fields/{field_id}/water-weather",
    response_model=WaterWeatherResponse,
    status_code=status.HTTP_200_OK,
    summary="Get NASA POWER daily weather for a saved field's location",
)
async def field_water_weather(
    field_id: int,
    start: date,
    end: date,
    service: WaterWeatherServiceDep,
) -> WaterWeatherResponse:
    return await service.get_field_weather(field_id, start, end)


@router.post(
    "/water-weather/by-location",
    response_model=WaterWeatherResponse,
    status_code=status.HTTP_200_OK,
    summary="Get NASA POWER daily weather for an explicit device/browser-supplied location",
)
async def location_water_weather(
    request: WaterWeatherByLocationRequest,
    service: StatelessWaterWeatherServiceDep,
) -> WaterWeatherResponse:
    return await service.get_location_weather(request)


@router.post(
    "/water-weather/summary/by-location",
    response_model=WaterWeatherSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary=(
        "Get an aggregated NASA POWER daily weather summary for an explicit location "
        "(no DB writes)"
    ),
)
async def location_water_weather_summary(
    request: WaterWeatherByLocationRequest,
    service: StatelessWaterWeatherServiceDep,
) -> WaterWeatherSummaryResponse:
    return await service.get_location_summary(request)
