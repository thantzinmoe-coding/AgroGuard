from fastapi import APIRouter

from app.api.dependencies import BillingServiceDep, CurrentUserDep, ServiceKeyDep
from app.schemas.billing import (
    CheckoutRequest,
    CheckoutResponse,
    ConsumeFarmResponse,
    EntitlementsResponse,
    FarmRequest,
)

router = APIRouter(tags=["billing"])


@router.get("/me/entitlements", response_model=EntitlementsResponse)
async def my_entitlements(
    user: CurrentUserDep,
    service: BillingServiceDep,
) -> EntitlementsResponse:
    return await service.get_entitlements(user.id)


@router.post("/billing/mock-checkout", response_model=CheckoutResponse)
async def mock_checkout(
    payload: CheckoutRequest,
    user: CurrentUserDep,
    service: BillingServiceDep,
) -> CheckoutResponse:
    return await service.mock_checkout(user, payload)


@router.post("/billing/cancel", response_model=EntitlementsResponse)
async def cancel(
    user: CurrentUserDep,
    service: BillingServiceDep,
) -> EntitlementsResponse:
    return await service.cancel_subscription(user)


@router.post("/internal/entitlements/consume-farm", response_model=ConsumeFarmResponse)
async def consume_farm(
    payload: FarmRequest,
    _: ServiceKeyDep,
    service: BillingServiceDep,
) -> ConsumeFarmResponse:
    return await service.consume_farm(payload)


@router.post("/internal/entitlements/release-farm", response_model=EntitlementsResponse)
async def release_farm(
    payload: FarmRequest,
    _: ServiceKeyDep,
    service: BillingServiceDep,
) -> EntitlementsResponse:
    return await service.release_farm(payload)


@router.post("/admin/demo/reset", response_model=EntitlementsResponse)
async def demo_reset(
    user: CurrentUserDep,
    service: BillingServiceDep,
) -> EntitlementsResponse:
    return await service.demo_reset(user)
