from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import Assessment


class AssessmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def add(self, assessment: Assessment) -> Assessment:
        self.session.add(assessment)
        return assessment

    async def get_latest_for_field(self, field_id: int) -> Assessment | None:
        result = await self.session.execute(
            select(Assessment)
            .where(Assessment.field_id == field_id)
            .order_by(Assessment.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_for_field(
        self,
        field_id: int,
        *,
        window_start: datetime | None = None,
        window_end: datetime | None = None,
        limit: int | None = None,
    ) -> list[Assessment]:
        query = (
            select(Assessment)
            .where(Assessment.field_id == field_id)
            .order_by(Assessment.created_at.desc())
        )
        if window_start is not None and window_end is not None:
            query = query.where(
                Assessment.created_at >= window_start,
                Assessment.created_at <= window_end,
            )
        if limit is not None:
            query = query.limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def delete_by_field(self, field_id: int) -> None:
        await self.session.execute(delete(Assessment).where(Assessment.field_id == field_id))

    async def flush(self) -> None:
        await self.session.flush()

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, assessment: Assessment) -> Assessment:
        await self.session.refresh(assessment)
        return assessment
