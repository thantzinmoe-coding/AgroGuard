from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sensor_device import SensorDevice
from app.models.sensor_observation import SensorObservation


class ObservationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_event_id(self, event_id: str) -> SensorObservation | None:
        result = await self.session.execute(
            select(SensorObservation).where(SensorObservation.event_id == event_id)
        )
        return result.scalar_one_or_none()

    def add(self, observation: SensorObservation) -> SensorObservation:
        self.session.add(observation)
        return observation

    async def get_latest_for_field(self, field_id: int) -> SensorObservation | None:
        result = await self.session.execute(
            select(SensorObservation)
            .join(SensorDevice, SensorDevice.id == SensorObservation.device_id)
            .where(SensorDevice.field_id == field_id)
            .order_by(SensorObservation.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_for_field(
        self,
        field_id: int,
        *,
        window_start: datetime | None = None,
        window_end: datetime | None = None,
        limit: int = 200,
    ) -> list[SensorObservation]:
        query = (
            select(SensorObservation)
            .join(SensorDevice, SensorDevice.id == SensorObservation.device_id)
            .where(SensorDevice.field_id == field_id)
            .order_by(SensorObservation.recorded_at.desc())
        )
        if window_start is not None and window_end is not None:
            query = query.where(
                SensorObservation.recorded_at >= window_start,
                SensorObservation.recorded_at <= window_end,
            )
        query = query.limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def list_soil_moisture_readings_for_field(
        self, field_id: int
    ) -> list[SensorObservation]:
        result = await self.session.execute(
            select(SensorObservation)
            .join(SensorDevice, SensorDevice.id == SensorObservation.device_id)
            .where(
                SensorDevice.field_id == field_id,
                SensorObservation.soil_moisture.is_not(None),
            )
            .order_by(SensorObservation.recorded_at.asc(), SensorObservation.id.asc())
        )
        return list(result.scalars().all())

    async def list_factor_values_in_window(
        self,
        *,
        field_id: int,
        factor: str,
        window_start: datetime,
        window_end: datetime,
        exclude_observation_id: int | None,
    ) -> list[float]:
        column = getattr(SensorObservation, factor)
        query = (
            select(column)
            .join(SensorDevice, SensorDevice.id == SensorObservation.device_id)
            .where(
                SensorDevice.field_id == field_id,
                column.is_not(None),
                SensorObservation.recorded_at >= window_start,
                SensorObservation.recorded_at <= window_end,
            )
        )
        if exclude_observation_id is not None:
            query = query.where(SensorObservation.id != exclude_observation_id)
        result = await self.session.execute(query)
        return [row[0] for row in result.all()]

    async def delete_by_device_ids(self, device_ids: list[int]) -> None:
        if not device_ids:
            return
        await self.session.execute(
            delete(SensorObservation).where(SensorObservation.device_id.in_(device_ids))
        )

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, observation: SensorObservation) -> SensorObservation:
        await self.session.refresh(observation)
        return observation
