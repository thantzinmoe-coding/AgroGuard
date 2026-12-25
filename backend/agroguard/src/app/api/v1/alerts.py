from fastapi import APIRouter, Query, status

from app.api.dependencies import AlertServiceDep
from app.schemas.alert import AlertResponse, NotificationResponse

router = APIRouter(tags=["alerts"])


@router.get(
    "/alerts",
    response_model=list[AlertResponse],
    status_code=status.HTTP_200_OK,
    summary="List alerts with optional field/status filter",
)
async def list_alerts(
    service: AlertServiceDep,
    field_id: int | None = None,
    alert_status: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
):
    return await service.list_alerts(
        field_id=field_id,
        alert_status=alert_status,
        limit=limit,
    )


@router.get(
    "/fields/{field_id}/alerts",
    response_model=list[AlertResponse],
    status_code=status.HTTP_200_OK,
    summary="List alerts for a specific field",
)
async def field_alerts(
    field_id: int,
    service: AlertServiceDep,
    limit: int = Query(50, ge=1, le=200),
):
    return await service.list_alerts(field_id=field_id, limit=limit)


@router.patch(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertResponse,
    status_code=status.HTTP_200_OK,
    summary="Acknowledge an alert",
)
async def acknowledge_alert(alert_id: int, service: AlertServiceDep):
    return await service.acknowledge_alert(alert_id)


@router.patch(
    "/alerts/{alert_id}/resolve",
    response_model=AlertResponse,
    status_code=status.HTTP_200_OK,
    summary="Resolve an alert",
)
async def resolve_alert(alert_id: int, service: AlertServiceDep):
    return await service.resolve_alert(alert_id)


@router.get(
    "/notifications",
    response_model=list[NotificationResponse],
    status_code=status.HTTP_200_OK,
    summary="List notification deliveries",
)
async def list_notifications(
    service: AlertServiceDep,
    limit: int = Query(50, ge=1, le=200),
):
    return await service.list_notifications(limit=limit)
