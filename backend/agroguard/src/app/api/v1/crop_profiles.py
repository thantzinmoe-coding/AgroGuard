from fastapi import APIRouter, status

from app.api.dependencies import CropServiceDep
from app.schemas.crop_profile import CropProfileResponse

router = APIRouter(tags=["crop-profiles"])


@router.get(
    "/crop-profiles",
    response_model=list[CropProfileResponse],
    status_code=status.HTTP_200_OK,
    summary="List crop profiles with their requirements",
)
async def list_crop_profiles(service: CropServiceDep) -> list[CropProfileResponse]:
    return await service.list_profiles()
