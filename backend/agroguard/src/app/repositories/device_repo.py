from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sensor_device import SensorDevice


class DeviceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, device_id: int) -> SensorDevice | None:
        return await self.session.get(SensorDevice, device_id)

    async def get_by_device_id(self, external_device_id: str) -> SensorDevice | None:
        result = await self.session.execute(
            select(SensorDevice).where(SensorDevice.device_id == external_device_id)
        )
        return result.scalar_one_or_none()

    def add(self, device: SensorDevice) -> SensorDevice:
        self.session.add(device)
        return device

    async def list_ids_by_field(self, field_id: int) -> list[int]:
        result = await self.session.execute(
            select(SensorDevice.id).where(SensorDevice.field_id == field_id)
        )
        return [row[0] for row in result.all()]

    async def count_status_by_field(self, field_id: int) -> tuple[int, int, int]:
        result = await self.session.execute(
            select(
                func.count(SensorDevice.id),
                func.count(SensorDevice.id).filter(SensorDevice.is_stale == False),  # noqa: E712
                func.count(SensorDevice.id).filter(SensorDevice.is_stale == True),  # noqa: E712
            ).where(SensorDevice.field_id == field_id)
        )
        total, active, stale = result.one()
        return int(total), int(active), int(stale)

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, device: SensorDevice) -> SensorDevice:
        await self.session.refresh(device)
        return device
