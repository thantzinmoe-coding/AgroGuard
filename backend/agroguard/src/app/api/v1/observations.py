from fastapi import APIRouter, status

from app.api.dependencies import ObservationServiceDep
from app.schemas.sensor_observation import (
    IngestObservationRequest,
    ObservationResponse,
    SimulateObservationRequest,
)

router = APIRouter(tags=["observations"])


@router.post(
    "/observations/ingest",
    response_model=ObservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Accept normalized sensor readings from a device",
)
async def ingest_observation(
    request: IngestObservationRequest,
    service: ObservationServiceDep,
) -> ObservationResponse:
    return await service.ingest_observation(request)


@router.post(
    "/observations/simulate",
    response_model=ObservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a simulated observation for manual scenario testing",
)
async def simulate_observation(
    request: SimulateObservationRequest,
    service: ObservationServiceDep,
) -> ObservationResponse:
    return await service.simulate_observation(request)
