from __future__ import annotations

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.repositories.field_repo import FieldRepository
from app.repositories.observation_repo import ObservationRepository
from app.schemas.water_forecast import ForecastPoint, WaterForecastResponse

# A forecast and reliability count both need enough real history to mean
# anything; below this, there is nothing honest to show.
MIN_OBSERVATIONS = 10

MODEL_VERSION = "persistence-v1"
_HORIZON_OFFSETS_HOURS = (1, 6, 12, 24)


class WaterForecastService:
    def __init__(
        self,
        field_repo: FieldRepository,
        observation_repo: ObservationRepository,
    ) -> None:
        self.field_repo = field_repo
        self.observation_repo = observation_repo

    async def get_field_water_forecast(self, field_id: int) -> WaterForecastResponse:
        field = await self.field_repo.get_by_id(field_id)
        if not field:
            raise NotFoundError("Field not found")
        return await self.compute_forecast(field_id)

    async def compute_forecast(self, field_id: int) -> WaterForecastResponse:
        readings = await self.observation_repo.list_soil_moisture_readings_for_field(field_id)
        sample_count = len(readings)

        if sample_count < MIN_OBSERVATIONS:
            return WaterForecastResponse(
                field_id=field_id,
                evidence_status="insufficient_data",
                reason=(
                    f"Only {sample_count} soil-moisture reading(s) recorded for this field; "
                    f"at least {MIN_OBSERVATIONS} are needed before a baseline forecast can "
                    "be computed."
                ),
                sample_count=sample_count,
                horizon_hours=None,
                points=[],
                model_version=None,
                evaluated_pairs=None,
                within_range_count=None,
            )

        latest = readings[-1]
        base_time = latest.recorded_at
        last_value = latest.soil_moisture

        points = [
            ForecastPoint(at=base_time + timedelta(hours=hours), p50=last_value)
            for hours in _HORIZON_OFFSETS_HOURS
        ]

        return WaterForecastResponse(
            field_id=field_id,
            evidence_status="ok",
            reason=None,
            sample_count=sample_count,
            horizon_hours=_HORIZON_OFFSETS_HOURS[-1],
            points=points,
            model_version=MODEL_VERSION,
            evaluated_pairs=None,
            within_range_count=None,
        )


async def get_water_forecast(session: AsyncSession, field_id: int) -> WaterForecastResponse:
    return await WaterForecastService(
        field_repo=FieldRepository(session),
        observation_repo=ObservationRepository(session),
    ).compute_forecast(field_id)
