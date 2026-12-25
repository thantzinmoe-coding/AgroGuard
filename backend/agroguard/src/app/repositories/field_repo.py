from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.field import Field
from app.models.field_context_snapshot import FieldContextSnapshot


class FieldRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, field_id: int) -> Field | None:
        return await self.session.get(Field, field_id)

    async def get_latest_context_snapshot(self, field_id: int) -> FieldContextSnapshot | None:
        result = await self.session.execute(
            select(FieldContextSnapshot)
            .where(FieldContextSnapshot.field_id == field_id)
            .order_by(FieldContextSnapshot.captured_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
