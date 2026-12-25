from __future__ import annotations

from app.core.exceptions import ConflictError
from app.models.sensor_device import SensorDevice
from app.repositories.device_repo import DeviceRepository
from app.schemas.sensor_device import RegisterDeviceRequest, SensorDeviceResponse


class DeviceService:
    def __init__(self, device_repo: DeviceRepository) -> None:
        self.device_repo = device_repo

    async def register_device(self, request: RegisterDeviceRequest) -> SensorDeviceResponse:
        existing = await self.device_repo.get_by_device_id(request.device_id)
        if existing is not None:
            raise ConflictError("A device with this device_id is already registered")

        device = SensorDevice(
            field_id=request.field_id,
            name=request.name,
            transport_type=request.transport_type,
            device_id=request.device_id,
            is_simulated=request.is_simulated,
        )
        self.device_repo.add(device)
        await self.device_repo.commit()
        await self.device_repo.refresh(device)

        return SensorDeviceResponse(
            id=device.id,
            field_id=device.field_id,
            name=device.name,
            transport_type=device.transport_type,
            device_id=device.device_id,
            is_simulated=device.is_simulated,
            is_stale=device.is_stale,
            last_seen_at=device.last_seen_at,
            created_at=device.created_at,
        )
