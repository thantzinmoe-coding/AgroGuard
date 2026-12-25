from fastapi import APIRouter, status

from app.api.dependencies import DemoServiceDep
from app.schemas.demo import DemoResetRequest
from app.services.demo_service import DemoService

router = APIRouter(tags=["demo"])


@router.get(
    "/demo-scenarios",
    status_code=status.HTTP_200_OK,
    summary="List available demo scenarios",
)
async def demo_scenarios() -> list[dict[str, str]]:
    return DemoService.list_scenarios()


@router.post(
    "/demo-scenarios/{scenario_id}/reset",
    status_code=status.HTTP_200_OK,
    summary="Reset a specific demo scenario",
)
async def reset_demo_scenario(
    scenario_id: str,
    service: DemoServiceDep,
) -> dict[str, str]:
    return await service.reset_scenario(scenario_id)


@router.post(
    "/demo/reset",
    status_code=status.HTTP_200_OK,
    summary="Full demo reset - clear and re-seed demo data",
)
async def reset_demo(
    data: DemoResetRequest,
    service: DemoServiceDep,
) -> dict[str, str]:
    return await service.reset_demo(data)
