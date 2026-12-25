from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.subscription import Subscription
from app.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def add(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

    async def insert_ignore_conflict(self, *, email: str, display_name: str) -> None:
        await self.session.execute(
            insert(User)
            .values(email=email, display_name=display_name)
            .on_conflict_do_nothing(index_elements=["email"])
        )

    async def ensure_subscription(
        self,
        *,
        user_id: int,
        plan: str = "free",
        status: str = "active",
        current_period_end: datetime | None = None,
    ) -> None:
        await self.session.execute(
            insert(Subscription)
            .values(
                user_id=user_id,
                plan=plan,
                status=status,
                current_period_end=current_period_end,
            )
            .on_conflict_do_nothing(index_elements=["user_id"])
        )

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def refresh(self, user: User) -> User:
        await self.session.refresh(user)
        return user
