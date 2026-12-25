from fastapi import APIRouter, status

from app.api.dependencies import CropServiceDep
from app.schemas.crop_profile import CropSuitabilityRequest, CropSuitabilityResponse

router = APIRouter(tags=["crop-suitability"])


@router.post(
    "/crop-suitability",
    response_model=CropSuitabilityResponse,
    status_code=status.HTTP_200_OK,
    summary="Score a field against a crop profile",
)
async def evaluate_crop_suitability(
    request: CropSuitabilityRequest,
    service: CropServiceDep,
) -> CropSuitabilityResponse:
    return await service.evaluate_suitability(request)
