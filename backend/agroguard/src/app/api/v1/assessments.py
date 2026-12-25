from fastapi import APIRouter, status

from app.api.dependencies import AssessmentServiceDep
from app.schemas.assessment import AssessmentResponse, FieldStatusResponse

router = APIRouter(tags=["assessments"])


@router.get(
    "/fields/{field_id}/current-status",
    response_model=FieldStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get the latest assessment for a field",
)
async def get_field_current_status(
    field_id: int,
    service: AssessmentServiceDep,
) -> FieldStatusResponse:
    return await service.get_field_current_status(field_id)


@router.get(
    "/fields/{field_id}/assessment-history",
    response_model=list[AssessmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Get assessment timeline for a field",
)
async def get_field_assessment_history(
    field_id: int,
    service: AssessmentServiceDep,
) -> list[AssessmentResponse]:
    return await service.get_field_assessment_history(field_id)
