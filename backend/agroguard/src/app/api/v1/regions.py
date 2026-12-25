from fastapi import APIRouter, status

from app.api.dependencies import RegionServiceDep
from app.schemas.region import RegionResponse

router = APIRouter(tags=["regions"])


@router.get(
    "/regions",
    response_model=list[RegionResponse],
    status_code=status.HTTP_200_OK,
    summary="List all Myanmar regions",
)
async def list_regions(service: RegionServiceDep):
    return await service.list_regions()
