from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment
from app.models.simulated_farm import SimulatedFarm
from app.models.subscription import Subscription
from app.models.user import User


class BillingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def acquire_user_lock(self, user_id: int) -> None:
        await self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": user_id})

    async def get_user(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_subscription(self, user_id: int) -> Subscription | None:
        return await self.session.get(Subscription, user_id)

    async def upsert_subscription(
        self,
        user_id: int,
        *,
        plan: str,
        status: str,
        current_period_end: datetime | None,
        updated_at: datetime,
    ) -> Subscription:
        subscription = await self.session.get(Subscription, user_id)
        if subscription is None:
            subscription = Subscription(
                user_id=user_id,
                plan=plan,
                status=status,
                current_period_end=current_period_end,
            )
            self.session.add(subscription)
        else:
            subscription.plan = plan
            subscription.status = status
            subscription.current_period_end = current_period_end
            subscription.updated_at = updated_at
        return subscription

    def add_payment(self, payment: Payment) -> Payment:
        self.session.add(payment)
        return payment

    async def count_simulated_farms(self, user_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(SimulatedFarm)
            .where(SimulatedFarm.user_id == user_id)
        )
        return int(result.scalar_one())

    async def get_simulated_farm(self, user_id: int, parcel_id: str) -> SimulatedFarm | None:
        return await self.session.get(SimulatedFarm, (user_id, parcel_id))

    async def record_simulated_farm_run(
        self, user_id: int, parcel_id: str, now: datetime
    ) -> None:
        statement = insert(SimulatedFarm).values(
            user_id=user_id,
            parcel_id=parcel_id,
            first_run_at=now,
            last_run_at=now,
            run_count=1,
        )
        statement = statement.on_conflict_do_update(
            index_elements=["user_id", "parcel_id"],
            set_={"last_run_at": now, "run_count": SimulatedFarm.run_count + 1},
        )
        await self.session.execute(statement)

    async def decrement_or_delete_simulated_farm(self, farm: SimulatedFarm) -> None:
        if farm.run_count <= 1:
            await self.session.delete(farm)
        else:
            farm.run_count -= 1

    async def delete_user_simulated_farms(self, user_id: int) -> None:
        await self.session.execute(
            delete(SimulatedFarm).where(SimulatedFarm.user_id == user_id)
        )

    async def delete_user_payments(self, user_id: int) -> None:
        await self.session.execute(delete(Payment).where(Payment.user_id == user_id))

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
