from fastapi import APIRouter, status

from app.api.dependencies import FieldServiceDep
from app.schemas.field import SelectFieldRequest, SelectFieldResponse

router = APIRouter(tags=["fields"])


@router.post(
    "/fields/select",
    response_model=SelectFieldResponse,
    status_code=status.HTTP_200_OK,
    summary="Select a seeded field and return its context + available crops",
)
async def select_field(
    request: SelectFieldRequest,
    service: FieldServiceDep,
) -> SelectFieldResponse:
    return await service.select_field(request)
