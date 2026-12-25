from fastapi import APIRouter, status

from app.api.dependencies import DeviceServiceDep
from app.schemas.sensor_device import RegisterDeviceRequest, SensorDeviceResponse

router = APIRouter(tags=["devices"])


@router.post(
    "/devices/register",
    response_model=SensorDeviceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Wokwi device for a field",
)
async def register_device(
    request: RegisterDeviceRequest,
    service: DeviceServiceDep,
) -> SensorDeviceResponse:
    return await service.register_device(request)
