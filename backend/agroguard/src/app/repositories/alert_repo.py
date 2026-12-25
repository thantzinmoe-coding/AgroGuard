from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.notification_delivery import Notification


class AlertRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, alert_id: int) -> Alert | None:
        return await self.session.get(Alert, alert_id)

    async def list_alerts(
        self,
        *,
        field_id: int | None = None,
        alert_status: str | None = None,
        limit: int = 50,
    ) -> list[Alert]:
        query = select(Alert).order_by(Alert.opened_at.desc()).limit(limit)
        if field_id is not None:
            query = query.where(Alert.field_id == field_id)
        if alert_status:
            query = query.where(Alert.status == alert_status)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def find_recent_by_risk(
        self,
        *,
        field_id: int,
        risk_type: str | None,
        since: datetime,
    ) -> Alert | None:
        result = await self.session.execute(
            select(Alert)
            .where(
                Alert.field_id == field_id,
                Alert.risk_type == risk_type,
                Alert.opened_at >= since,
            )
            .order_by(Alert.opened_at.desc())
        )
        return result.scalar_one_or_none()

    async def add_alert(self, alert: Alert) -> Alert:
        self.session.add(alert)
        await self.session.flush()
        return alert

    async def get_latest_notification_status(self, alert_id: int) -> str | None:
        result = await self.session.execute(
            select(Notification.status)
            .where(Notification.alert_id == alert_id)
            .order_by(Notification.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    def add_notification(self, notification: Notification) -> Notification:
        self.session.add(notification)
        return notification

    async def list_notifications(self, *, limit: int = 50) -> list[Notification]:
        result = await self.session.execute(
            select(Notification).order_by(Notification.id.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def delete_by_field_with_notifications(self, field_id: int) -> None:
        result = await self.session.execute(select(Alert).where(Alert.field_id == field_id))
        for alert in result.scalars().all():
            await self.session.execute(
                delete(Notification).where(Notification.alert_id == alert.id)
            )
        await self.session.execute(delete(Alert).where(Alert.field_id == field_id))

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, alert: Alert) -> Alert:
        await self.session.refresh(alert)
        return alert
