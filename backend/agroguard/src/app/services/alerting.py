from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.alert import Alert
from app.models.assessment import Assessment
from app.models.field import Field
from app.models.notification_delivery import Notification
from app.repositories.alert_repo import AlertRepository
from app.services.telegram import format_alert_message, send_telegram_message


class AlertService:
    def __init__(self, alert_repo: AlertRepository) -> None:
        self.alert_repo = alert_repo

    async def list_alerts(
        self,
        *,
        field_id: int | None = None,
        alert_status: str | None = None,
        limit: int = 50,
    ) -> list[Alert]:
        return await self.alert_repo.list_alerts(
            field_id=field_id,
            alert_status=alert_status,
            limit=limit,
        )

    async def list_notifications(self, *, limit: int = 50) -> list[Notification]:
        return await self.alert_repo.list_notifications(limit=limit)

    async def create_alert_for_assessment(
        self,
        *,
        field: Field,
        assessment: Assessment,
    ) -> tuple[Alert | None, Notification | None]:
        if assessment.status not in {"warning", "critical"}:
            return None, None

        now = datetime.now(UTC)
        cooldown_start = now - timedelta(hours=1)
        recent = await self.alert_repo.find_recent_by_risk(
            field_id=field.id,
            risk_type=assessment.primary_risk,
            since=cooldown_start,
        )

        fingerprint = f"{field.id}:{assessment.primary_risk}:{assessment.status}"
        if recent:
            latest_status = await self.alert_repo.get_latest_notification_status(recent.id)
            if latest_status == "sent":
                suppressed = Notification(
                    alert_id=recent.id,
                    channel="telegram",
                    destination_ref="cooldown",
                    delivery_key=f"{recent.fingerprint}:cooldown:{now.isoformat()}",
                    status="suppressed",
                    attempt_count=0,
                    last_error_code="cooldown_active",
                )
                self.alert_repo.add_notification(suppressed)
                return recent, suppressed

        alert = Alert(
            field_id=field.id,
            assessment_id=assessment.id,
            fingerprint=fingerprint,
            severity=assessment.status,
            risk_type=assessment.primary_risk or "unknown",
            message=assessment.recommendation or "No recommendation",
            status="open",
            opened_at=now,
        )
        await self.alert_repo.add_alert(alert)

        settings = get_settings()
        delivery = Notification(
            alert_id=alert.id,
            channel="telegram",
            destination_ref=settings.telegram_chat_id or "not-configured",
            delivery_key=f"{fingerprint}:{assessment.id}",
            status="pending",
            attempt_count=1,
        )
        result_tg = send_telegram_message(
            format_alert_message(
                field_name=field.name,
                risk_type=assessment.primary_risk or "unknown",
                recommendation=assessment.recommendation or "No recommendation",
                health_score=assessment.health_score,
                evidence=assessment.evidence,
            )
        )
        delivery.status = result_tg.status
        delivery.last_error_code = result_tg.error_code
        if result_tg.status == "sent":
            delivery.sent_at = now
        self.alert_repo.add_notification(delivery)
        return alert, delivery

    async def acknowledge_alert(self, alert_id: int) -> Alert:
        alert = await self.alert_repo.get_by_id(alert_id)
        if not alert:
            raise NotFoundError("Alert not found")
        alert.status = "acknowledged"
        alert.acknowledged_at = datetime.now(UTC)
        await self.alert_repo.commit()
        await self.alert_repo.refresh(alert)
        return alert

    async def resolve_alert(self, alert_id: int) -> Alert:
        alert = await self.alert_repo.get_by_id(alert_id)
        if not alert:
            raise NotFoundError("Alert not found")
        alert.status = "resolved"
        alert.resolved_at = datetime.now(UTC)
        await self.alert_repo.commit()
        await self.alert_repo.refresh(alert)
        return alert


async def create_alert_for_assessment(
    session: AsyncSession,
    *,
    field: Field,
    assessment: Assessment,
) -> tuple[Alert | None, Notification | None]:
    return await AlertService(AlertRepository(session)).create_alert_for_assessment(
        field=field,
        assessment=assessment,
    )


async def acknowledge_alert(session: AsyncSession, alert_id: int) -> Alert | None:
    try:
        return await AlertService(AlertRepository(session)).acknowledge_alert(alert_id)
    except NotFoundError:
        return None


async def resolve_alert(session: AsyncSession, alert_id: int) -> Alert | None:
    try:
        return await AlertService(AlertRepository(session)).resolve_alert(alert_id)
    except NotFoundError:
        return None
