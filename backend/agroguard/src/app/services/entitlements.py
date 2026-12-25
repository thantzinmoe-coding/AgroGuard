from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.subscription import Subscription
from app.repositories.billing_repo import BillingRepository


@dataclass(frozen=True)
class Entitlements:
    plan: str
    status: str
    farms_used: int
    farms_limit: int | None
    current_period_end: datetime | None

    @property
    def farms_left(self) -> int | None:
        if self.farms_limit is None:
            return None
        return max(self.farms_limit - self.farms_used, 0)


def _is_pro(subscription: Subscription | None) -> bool:
    if subscription is None or subscription.plan != "pro" or subscription.status != "active":
        return False
    end = subscription.current_period_end
    return end is None or end > datetime.now(UTC)


async def get_entitlements_from_repo(repo: BillingRepository, user_id: int) -> Entitlements:
    subscription = await repo.get_subscription(user_id)
    pro = _is_pro(subscription)
    return Entitlements(
        plan="pro" if pro else "free",
        status=subscription.status if subscription else "active",
        farms_used=await repo.count_simulated_farms(user_id),
        farms_limit=None if pro else get_settings().free_farm_limit,
        current_period_end=subscription.current_period_end if subscription else None,
    )


async def consume_farm_from_repo(
    repo: BillingRepository, user_id: int, parcel_id: str
) -> tuple[bool, Entitlements]:
    await repo.acquire_user_lock(user_id)
    subscription = await repo.get_subscription(user_id)
    limit = None if _is_pro(subscription) else get_settings().free_farm_limit
    existing = await repo.get_simulated_farm(user_id, parcel_id)
    if (
        existing is None
        and limit is not None
        and await repo.count_simulated_farms(user_id) >= limit
    ):
        await repo.rollback()
        return False, await get_entitlements_from_repo(repo, user_id)
    await repo.record_simulated_farm_run(user_id, parcel_id, datetime.now(UTC))
    await repo.commit()
    return True, await get_entitlements_from_repo(repo, user_id)


async def release_farm_from_repo(
    repo: BillingRepository, user_id: int, parcel_id: str
) -> Entitlements:
    await repo.acquire_user_lock(user_id)
    farm = await repo.get_simulated_farm(user_id, parcel_id)
    if farm is not None:
        await repo.decrement_or_delete_simulated_farm(farm)
        await repo.commit()
    return await get_entitlements_from_repo(repo, user_id)


# Session-level convenience helpers preserved for direct callers.
async def farms_used(session: AsyncSession, user_id: int) -> int:
    return await BillingRepository(session).count_simulated_farms(user_id)


async def get_entitlements(session: AsyncSession, user_id: int) -> Entitlements:
    return await get_entitlements_from_repo(BillingRepository(session), user_id)


async def consume_farm(
    session: AsyncSession, user_id: int, parcel_id: str
) -> tuple[bool, Entitlements]:
    return await consume_farm_from_repo(BillingRepository(session), user_id, parcel_id)


async def release_farm(session: AsyncSession, user_id: int, parcel_id: str) -> Entitlements:
    return await release_farm_from_repo(BillingRepository(session), user_id, parcel_id)
