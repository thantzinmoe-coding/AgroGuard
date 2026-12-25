from __future__ import annotations

from datetime import date

from app.core.exceptions import (
    BadGatewayError,
    InternalServerError,
    NotFoundError,
    ValidationError,
)
from app.repositories.field_repo import FieldRepository
from app.schemas.water_weather import (
    DailyWeatherDayResponse,
    WaterWeatherByLocationRequest,
    WaterWeatherResponse,
    WaterWeatherSummaryResponse,
)
from app.services import nasa_power


def _to_response(
    result: nasa_power.DailyWeatherResult,
    *,
    location_mode: str,
    field_id: int | None,
) -> WaterWeatherResponse:
    return WaterWeatherResponse(
        source="NASA POWER",
        dataset="daily point gridded weather estimate",
        location_mode=location_mode,
        field_id=field_id,
        latitude=result.latitude,
        longitude=result.longitude,
        start_date=result.start,
        end_date=result.end,
        time_convention="NASA POWER local solar time",
        units=nasa_power.UNITS,
        days=[
            DailyWeatherDayResponse(
                date=d.day,
                temperature=d.temperature,
                relative_humidity=d.relative_humidity,
                precipitation=d.precipitation,
                solar_radiation=d.solar_radiation,
            )
            for d in result.days
        ],
        warnings=result.warnings,
    )


class WaterWeatherService:
    def __init__(self, field_repo: FieldRepository | None = None) -> None:
        self.field_repo = field_repo

    async def get_field_weather(
        self,
        field_id: int,
        start: date,
        end: date,
    ) -> WaterWeatherResponse:
        if self.field_repo is None:
            raise InternalServerError("Field repository is not configured.")
        field = await self.field_repo.get_by_id(field_id)
        if not field:
            raise NotFoundError("Field not found")

        try:
            nasa_power.validate_coordinates(field.latitude, field.longitude)
        except nasa_power.InvalidRequestError as exc:
            raise InternalServerError("This field's stored coordinates are invalid.") from exc

        try:
            result = await nasa_power.fetch_daily_weather(
                field.latitude, field.longitude, start, end
            )
        except nasa_power.InvalidRequestError as exc:
            raise ValidationError(str(exc)) from exc
        except nasa_power.NasaPowerUnavailableError as exc:
            raise BadGatewayError(str(exc)) from exc

        return _to_response(result, location_mode="saved_field", field_id=field.id)

    async def get_location_weather(
        self, request: WaterWeatherByLocationRequest
    ) -> WaterWeatherResponse:
        try:
            result = await nasa_power.fetch_daily_weather(
                request.latitude, request.longitude, request.start_date, request.end_date
            )
        except nasa_power.InvalidRequestError as exc:
            raise ValidationError(str(exc)) from exc
        except nasa_power.NasaPowerUnavailableError as exc:
            raise BadGatewayError(str(exc)) from exc

        return _to_response(result, location_mode="device_location", field_id=None)

    async def get_location_summary(
        self, request: WaterWeatherByLocationRequest
    ) -> WaterWeatherSummaryResponse:
        try:
            result = await nasa_power.fetch_daily_weather(
                request.latitude, request.longitude, request.start_date, request.end_date
            )
        except nasa_power.InvalidRequestError as exc:
            raise ValidationError(str(exc)) from exc
        except nasa_power.NasaPowerUnavailableError as exc:
            raise BadGatewayError(str(exc)) from exc

        summary = nasa_power.summarize_daily_weather(result)
        return WaterWeatherSummaryResponse(
            source="NASA POWER",
            dataset="daily point gridded weather estimate",
            latitude=result.latitude,
            longitude=result.longitude,
            start_date=result.start,
            end_date=result.end,
            time_convention="NASA POWER local solar time",
            units=nasa_power.UNITS,
            total_days=summary.total_days,
            valid_counts=summary.valid_counts,
            missing_counts=summary.missing_counts,
            total_precipitation_mm=summary.total_precipitation_mm,
            precipitation_coverage_complete=summary.precipitation_coverage_complete,
            mean_temperature_c=summary.mean_temperature_c,
            mean_relative_humidity_pct=summary.mean_relative_humidity_pct,
            mean_solar_radiation_mj_m2_day=summary.mean_solar_radiation_mj_m2_day,
            warnings=summary.warnings,
        )
