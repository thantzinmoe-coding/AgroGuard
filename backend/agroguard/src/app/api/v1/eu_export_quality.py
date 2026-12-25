from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import ExportQualityServiceDep
from app.schemas.eu_export_quality import (
    EUCriteriaImportValidateRequest,
    EUCriteriaImportValidateResponse,
    EUMemberStateEntry,
    EUReadinessResponse,
    EURequirementsResponse,
    FruitCatalogEntry,
)
from app.services.export_quality_service import ExportQualityService

router = APIRouter(tags=["export-quality-eu"])


@router.get(
    "/export/fruits",
    response_model=list[FruitCatalogEntry],
    status_code=status.HTTP_200_OK,
    summary="List the fruit catalog reused read-only from Crop Suggestion's existing dataset",
)
async def list_fruits() -> list[FruitCatalogEntry]:
    return ExportQualityService.list_fruits()


@router.get(
    "/export/eu/member-states",
    response_model=list[EUMemberStateEntry],
    status_code=status.HTTP_200_OK,
    summary="The 27 current EU Member States -- never includes UK/Switzerland/Norway",
)
async def list_eu_member_states() -> list[EUMemberStateEntry]:
    return ExportQualityService.list_eu_member_states()


@router.get(
    "/export/eu/requirements",
    response_model=EURequirementsResponse,
    status_code=status.HTTP_200_OK,
    summary="EU requirements applicable to one fruit/destination -- reference data, not a verdict",
)
async def get_eu_requirements(
    fruit: Annotated[str, Query()],
    member_state: Annotated[str | None, Query(alias="memberState")] = None,
) -> EURequirementsResponse:
    return ExportQualityService.get_eu_requirements(
        fruit=fruit,
        member_state=member_state,
    )


@router.get(
    "/export/lots/{lot_id}/eu-readiness",
    response_model=EUReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="EU readiness for one lot -- never APPROVED/CERTIFIED, see EUReadinessResponse.status",
)
async def get_eu_readiness(
    lot_id: int,
    fruit: Annotated[str, Query()],
    service: ExportQualityServiceDep,
    member_state: Annotated[str | None, Query(alias="memberState")] = None,
) -> EUReadinessResponse:
    return await service.get_eu_readiness(
        lot_id=lot_id,
        fruit=fruit,
        member_state=member_state,
    )


@router.post(
    "/export/eu/criteria/import/validate",
    response_model=EUCriteriaImportValidateResponse,
    status_code=status.HTTP_200_OK,
    summary=(
        "Validate candidate EU criteria rows -- dry-run only, "
        "never writes the reference dataset or a database"
    ),
)
async def validate_eu_criteria_import(
    request: EUCriteriaImportValidateRequest,
) -> EUCriteriaImportValidateResponse:
    return ExportQualityService.validate_eu_criteria_import(request)
