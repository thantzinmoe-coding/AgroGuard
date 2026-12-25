from fastapi import APIRouter, status

from app.api.dependencies import GrowthServiceDep
from app.schemas.growth_simulation import GrowthSimulationResponse, GrowthStartRequest

router = APIRouter(tags=["simulations"])


@router.get(
    "/fields/{field_id}/growth-simulations",
    response_model=list[GrowthSimulationResponse],
    status_code=status.HTTP_200_OK,
    summary="List growth simulations for a field",
)
async def list_simulations(field_id: int, service: GrowthServiceDep):
    return await service.build_simulation_response(field_id)


@router.post(
    "/fields/{field_id}/growth-simulations/replay",
    response_model=list[GrowthSimulationResponse],
    status_code=status.HTTP_200_OK,
    summary="Replay growth simulations",
)
async def replay_simulations(field_id: int, service: GrowthServiceDep):
    return await service.build_simulation_response(field_id)


@router.post(
    "/fields/{field_id}/growth/start",
    response_model=list[GrowthSimulationResponse],
    status_code=status.HTTP_200_OK,
    summary="Start a growth replay with a scenario",
)
async def start_growth(
    field_id: int,
    data: GrowthStartRequest,
    service: GrowthServiceDep,
):
    return await service.start_growth_for_field(field_id, data.scenario)


@router.get(
    "/fields/{field_id}/growth/timeline",
    response_model=list[GrowthSimulationResponse],
    status_code=status.HTTP_200_OK,
    summary="Get growth timeline for a field",
)
async def growth_timeline(field_id: int, service: GrowthServiceDep):
    return await service.build_simulation_response(field_id)
