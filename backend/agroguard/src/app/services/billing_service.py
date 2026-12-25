from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, PaymentRequiredError, ValidationError
from app.models.payment import Payment
from app.models.user import User
from app.repositories.billing_repo import BillingRepository
from app.schemas.billing import (
    CheckoutRequest,
    CheckoutResponse,
    ConsumeFarmResponse,
    EntitlementsResponse,
    FarmRequest,
)
from app.services.entitlements import (
    Entitlements,
    consume_farm_from_repo,
    get_entitlements_from_repo,
    release_farm_from_repo,
)

PRO_PRICE_CENTS = 900
PRO_CURRENCY = "USD"
SUCCESS_CARD = "4242424242424242"
DECLINED_CARD = "4000000000000002"


def _to_response(value: Entitlements) -> EntitlementsResponse:
    return EntitlementsResponse(
        plan=value.plan,
        status=value.status,
        farms_used=value.farms_used,
        farms_limit=value.farms_limit,
        farms_left=value.farms_left,
        current_period_end=value.current_period_end,
    )


def _luhn_ok(number: str) -> bool:
    total = 0
    for index, digit in enumerate(reversed(number)):
        value = int(digit)
        if index % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _require_mock_billing() -> None:
    if get_settings().billing_mode != "mock":
        raise NotFoundError("Billing is not enabled.")


class BillingService:
    def __init__(self, billing_repo: BillingRepository) -> None:
        self.billing_repo = billing_repo

    async def get_entitlements(self, user_id: int) -> EntitlementsResponse:
        return _to_response(await get_entitlements_from_repo(self.billing_repo, user_id))

    async def mock_checkout(self, user: User, payload: CheckoutRequest) -> CheckoutResponse:
        _require_mock_billing()
        number = "".join(ch for ch in payload.card_number if ch not in " -")
        if not number.isdigit() or not 12 <= len(number) <= 19 or not _luhn_ok(number):
            raise ValidationError("Card number is not valid.")
        if not payload.cvc.isdigit():
            raise ValidationError("CVC is not valid.")
        now = datetime.now(UTC)
        if (payload.exp_year, payload.exp_month) < (now.year, now.month):
            raise ValidationError("Card has expired.")
        if number not in (SUCCESS_CARD, DECLINED_CARD):
            raise ValidationError("Only the test cards can be used in this demo.")

        last4 = number[-4:]
        declined = number == DECLINED_CARD
        payment = Payment(
            user_id=user.id,
            amount_cents=PRO_PRICE_CENTS,
            currency=PRO_CURRENCY,
            status="declined" if declined else "succeeded",
            card_last4=last4,
            failure_reason="card_declined" if declined else None,
        )
        self.billing_repo.add_payment(payment)
        if declined:
            await self.billing_repo.commit()
            raise PaymentRequiredError("Card declined.")

        period_end = now + timedelta(days=get_settings().pro_period_days)
        await self.billing_repo.upsert_subscription(
            user.id,
            plan="pro",
            status="active",
            current_period_end=period_end,
            updated_at=now,
        )
        await self.billing_repo.commit()
        return CheckoutResponse(
            payment_id=payment.id,
            status=payment.status,
            card_last4=last4,
            entitlements=_to_response(
                await get_entitlements_from_repo(self.billing_repo, user.id)
            ),
        )

    async def cancel_subscription(self, user: User) -> EntitlementsResponse:
        _require_mock_billing()
        subscription = await self.billing_repo.get_subscription(user.id)
        if subscription is not None:
            await self.billing_repo.upsert_subscription(
                user.id,
                plan="free",
                status="active",
                current_period_end=None,
                updated_at=datetime.now(UTC),
            )
            await self.billing_repo.commit()
        return _to_response(await get_entitlements_from_repo(self.billing_repo, user.id))

    async def consume_farm(self, payload: FarmRequest) -> ConsumeFarmResponse:
        if await self.billing_repo.get_user(payload.user_id) is None:
            raise NotFoundError("Unknown user.")
        allowed, value = await consume_farm_from_repo(
            self.billing_repo, payload.user_id, payload.parcel_id
        )
        if not allowed:
            raise PaymentRequiredError(
                {
                    "code": "farm_limit_reached",
                    "farms_used": value.farms_used,
                    "farms_limit": value.farms_limit,
                }
            )
        return ConsumeFarmResponse(allowed=True, entitlements=_to_response(value))

    async def release_farm(self, payload: FarmRequest) -> EntitlementsResponse:
        return _to_response(
            await release_farm_from_repo(self.billing_repo, payload.user_id, payload.parcel_id)
        )

    async def demo_reset(self, user: User) -> EntitlementsResponse:
        if get_settings().environment == "production":
            raise NotFoundError("Not found.")
        await self.billing_repo.delete_user_simulated_farms(user.id)
        await self.billing_repo.delete_user_payments(user.id)
        subscription = await self.billing_repo.get_subscription(user.id)
        if subscription is not None:
            pro = user.email == "pro@demo.com"
            subscription.plan = "pro" if pro else "free"
            subscription.status = "active"
            subscription.current_period_end = (
                datetime.now(UTC) + timedelta(days=365) if pro else None
            )
        await self.billing_repo.commit()
        return _to_response(await get_entitlements_from_repo(self.billing_repo, user.id))
