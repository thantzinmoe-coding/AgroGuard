from fastapi import APIRouter, Query, status

from app.api.dependencies import DashboardServiceDep
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard_data

router = APIRouter(tags=["dashboard"])


@router.get(
    "/dashboard/stats",
    response_model=DashboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Dashboard figures from real data sources",
)
async def get_dashboard_stats(
    service: DashboardServiceDep,
    crop: str = Query(default=dashboard_data.DEFAULT_PRICE_CROP),
) -> DashboardResponse:
    return await service.get_stats(crop=crop)
