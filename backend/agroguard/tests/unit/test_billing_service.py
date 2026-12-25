"""Fast unit tests for BillingService using a mocked BillingRepository."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, PaymentRequiredError, ValidationError
from app.models.payment import Payment
from app.models.subscription import Subscription
from app.models.user import User
from app.schemas.billing import CheckoutRequest, FarmRequest
from app.services.billing_service import DECLINED_CARD, SUCCESS_CARD, BillingService

pytestmark = pytest.mark.asyncio


def _mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.add_payment = MagicMock(side_effect=lambda p: setattr(p, "id", 101) or p)
    repo.get_subscription = AsyncMock(return_value=None)
    repo.count_simulated_farms = AsyncMock(return_value=0)
    repo.get_user = AsyncMock(return_value=User(id=1, email="free@demo.com", display_name="Demo"))
    repo.get_simulated_farm = AsyncMock(return_value=None)
    return repo


async def test_mock_checkout_disabled_returns_404(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "billing_mode", "off")
    service = BillingService(_mock_repo())
    user = User(id=1, email="free@demo.com", display_name="Demo")

    with pytest.raises(NotFoundError):
        await service.mock_checkout(
            user,
            CheckoutRequest(card_number=SUCCESS_CARD, exp_month=12, exp_year=2030, cvc="123"),
        )


async def test_mock_checkout_validates_card_and_declines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "billing_mode", "mock")
    repo = _mock_repo()
    service = BillingService(repo)
    user = User(id=1, email="free@demo.com", display_name="Demo")

    with pytest.raises(ValidationError):
        await service.mock_checkout(
            user,
            CheckoutRequest(card_number="1234567890123456", exp_month=12, exp_year=2030, cvc="123"),
        )

    with pytest.raises(PaymentRequiredError):
        await service.mock_checkout(
            user,
            CheckoutRequest(card_number=DECLINED_CARD, exp_month=12, exp_year=2030, cvc="123"),
        )
    repo.commit.assert_awaited_once()


async def test_mock_checkout_upgrades_subscription(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "billing_mode", "mock")
    repo = _mock_repo()
    pro_sub = Subscription(
        user_id=1,
        plan="pro",
        status="active",
        current_period_end=datetime.now(UTC) + timedelta(days=30),
    )
    repo.get_subscription.return_value = pro_sub
    service = BillingService(repo)
    user = User(id=1, email="free@demo.com", display_name="Demo")

    res = await service.mock_checkout(
        user,
        CheckoutRequest(card_number=SUCCESS_CARD, exp_month=12, exp_year=2030, cvc="123"),
    )
    assert res.status == "succeeded"
    assert res.card_last4 == "4242"
    assert res.entitlements.plan == "pro"
    repo.upsert_subscription.assert_awaited_once()
    assert isinstance(repo.add_payment.call_args[0][0], Payment)


async def test_consume_farm_enforces_free_limit() -> None:
    repo = _mock_repo()
    repo.count_simulated_farms.return_value = get_settings().free_farm_limit
    service = BillingService(repo)

    with pytest.raises(PaymentRequiredError) as exc_info:
        await service.consume_farm(FarmRequest(user_id=1, parcel_id="parcel-99"))
    assert exc_info.value.detail["code"] == "farm_limit_reached"
