from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import ExportQualityServiceDep
from app.schemas.export_quality import (
    ExportCertificateCreateRequest,
    ExportCertificateResponse,
    ExportLabResultCreateRequest,
    ExportLabResultResponse,
    ExportLotCreateRequest,
    ExportLotDetailResponse,
    ExportLotResponse,
    ExportQualityCriterionCreateRequest,
    ExportQualityCriterionResponse,
    ExportQualityGapResponse,
    ExportReadinessResponse,
    ExportTraceabilityResponse,
)

router = APIRouter(tags=["export-quality"])


@router.post(
    "/export/lots",
    response_model=ExportLotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a new export lot for a field",
)
async def create_export_lot(
    request: ExportLotCreateRequest,
    service: ExportQualityServiceDep,
):
    return await service.create_lot(request)


@router.get(
    "/export/lots",
    response_model=list[ExportLotResponse],
    status_code=status.HTTP_200_OK,
    summary="List export lots, optionally filtered by field",
)
async def list_export_lots(
    service: ExportQualityServiceDep,
    field_id: Annotated[int | None, Query(alias="fieldId")] = None,
):
    return await service.list_lots(field_id=field_id)


@router.get(
    "/export/lots/{lot_id}",
    response_model=ExportLotDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get one export lot with its lab results and certificates",
)
async def get_export_lot(
    lot_id: int,
    service: ExportQualityServiceDep,
) -> ExportLotDetailResponse:
    return await service.get_lot_detail(lot_id)


@router.post(
    "/export/lots/{lot_id}/lab-results",
    response_model=ExportLabResultResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a lab result for an export lot",
)
async def create_lab_result(
    lot_id: int,
    request: ExportLabResultCreateRequest,
    service: ExportQualityServiceDep,
):
    return await service.create_lab_result(lot_id, request)


@router.get(
    "/export/lots/{lot_id}/lab-results",
    response_model=list[ExportLabResultResponse],
    status_code=status.HTTP_200_OK,
    summary="List lab results for an export lot",
)
async def list_lab_results(lot_id: int, service: ExportQualityServiceDep):
    return await service.list_lab_results(lot_id)


@router.post(
    "/export/lots/{lot_id}/certificates",
    response_model=ExportCertificateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a certificate for an export lot",
)
async def create_certificate(
    lot_id: int,
    request: ExportCertificateCreateRequest,
    service: ExportQualityServiceDep,
) -> ExportCertificateResponse:
    return await service.create_certificate(lot_id, request)


@router.get(
    "/export/lots/{lot_id}/certificates",
    response_model=list[ExportCertificateResponse],
    status_code=status.HTTP_200_OK,
    summary="List certificates for an export lot",
)
async def list_certificates(
    lot_id: int,
    service: ExportQualityServiceDep,
) -> list[ExportCertificateResponse]:
    return await service.list_certificates(lot_id)


@router.get(
    "/export/lots/{lot_id}/readiness",
    response_model=ExportReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary=(
        "Compute export readiness for a lot from its actual records "
        "-- never APPROVED/CERTIFIED"
    ),
)
async def get_readiness(
    lot_id: int,
    service: ExportQualityServiceDep,
) -> ExportReadinessResponse:
    return await service.get_readiness(lot_id)


@router.get(
    "/export/lots/{lot_id}/evidence-pack",
    status_code=status.HTTP_200_OK,
    summary="Download a CSV evidence pack compiled from this lot's actual records",
)
async def get_evidence_pack(lot_id: int, service: ExportQualityServiceDep) -> Response:
    csv_text = await service.get_evidence_pack_csv(lot_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="export-lot-{lot_id}-evidence-pack.csv"'
        },
    )


@router.get(
    "/export/lots/{lot_id}/traceability",
    response_model=ExportTraceabilityResponse,
    status_code=status.HTTP_200_OK,
    summary="Real field-level context for a lot -- never claimed as lot-specific proof",
)
async def get_traceability(
    lot_id: int,
    service: ExportQualityServiceDep,
) -> ExportTraceabilityResponse:
    return await service.get_traceability(lot_id)


@router.post(
    "/export/lots/{lot_id}/criteria",
    response_model=ExportQualityCriterionResponse,
    status_code=status.HTTP_201_CREATED,
    summary=(
        "Record a buyer-specification quality criterion for a lot "
        "-- never a governed regulatory standard"
    ),
)
async def create_quality_criterion(
    lot_id: int,
    request: ExportQualityCriterionCreateRequest,
    service: ExportQualityServiceDep,
):
    return await service.create_quality_criterion(lot_id, request)


@router.get(
    "/export/lots/{lot_id}/criteria",
    response_model=list[ExportQualityCriterionResponse],
    status_code=status.HTTP_200_OK,
    summary="List quality criteria recorded for a lot",
)
async def list_quality_criteria(lot_id: int, service: ExportQualityServiceDep):
    return await service.list_quality_criteria(lot_id)


@router.get(
    "/export/lots/{lot_id}/quality-gaps",
    response_model=ExportQualityGapResponse,
    status_code=status.HTTP_200_OK,
    summary=(
        "Compare this lot's lab results against its recorded criteria "
        "-- never a compliance verdict"
    ),
)
async def get_quality_gaps(
    lot_id: int,
    service: ExportQualityServiceDep,
) -> ExportQualityGapResponse:
    return await service.get_quality_gaps(lot_id)
