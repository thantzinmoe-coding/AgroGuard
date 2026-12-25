"""Fast unit tests for UserService using a mocked UserRepository."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    SignupRequest,
    UserProfileUpdateRequest,
)
from app.schemas.billing import DemoLoginRequest
from app.services.user_service import UserService

pytestmark = pytest.mark.asyncio


def _make_user(
    *,
    user_id: int = 1,
    email: str = "farmer@example.com",
    display_name: str = "Aung",
    password: str = "Harvest2026!",
) -> User:
    now = datetime.now(UTC)
    return User(
        id=user_id,
        email=email,
        display_name=display_name,
        password_hash=hash_password(password),
        role="farmer",
        is_verified=False,
        created_at=now,
        updated_at=now,
        last_login_at=now,
    )


def _mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.get_by_email = AsyncMock(return_value=None)
    repo.add = AsyncMock()
    repo.insert_ignore_conflict = AsyncMock()
    repo.ensure_subscription = AsyncMock()
    repo.commit = AsyncMock()
    repo.rollback = AsyncMock()
    repo.refresh = AsyncMock()
    return repo


async def test_signup_creates_user_and_free_subscription(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    repo = _mock_repo()

    async def fake_add(user: User) -> User:
        user.id = 42
        user.role = "farmer"
        user.created_at = datetime.now(UTC)
        user.updated_at = user.created_at
        return user

    repo.add.side_effect = fake_add
    service = UserService(repo)

    res = await service.signup(
        SignupRequest(
            display_name="Aung Min",
            email="Aung@Example.com",
            password="FieldPassword123",
        )
    )
    assert res.user_id == 42
    assert res.email == "aung@example.com"
    assert res.access_token
    repo.ensure_subscription.assert_awaited_once()
    repo.commit.assert_awaited_once()


async def test_signup_rejects_duplicate_email() -> None:
    repo = _mock_repo()
    repo.get_by_email.return_value = _make_user()
    service = UserService(repo)

    with pytest.raises(ConflictError):
        await service.signup(
            SignupRequest(
                display_name="Dup",
                email="farmer@example.com",
                password="FieldPassword123",
            )
        )


async def test_login_succeeds_and_rejects_wrong_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    repo = _mock_repo()
    repo.get_by_email.return_value = _make_user(password="Correct123!")
    service = UserService(repo)

    ok = await service.login(LoginRequest(email="farmer@example.com", password="Correct123!"))
    assert ok.user_id == 1
    repo.commit.assert_awaited_once()

    with pytest.raises(UnauthorizedError):
        await service.login(LoginRequest(email="farmer@example.com", password="WrongPassword!"))


async def test_demo_login_blocked_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "environment", "production")
    service = UserService(_mock_repo())

    with pytest.raises(NotFoundError):
        await service.demo_login(DemoLoginRequest(email="free@demo.com"))


async def test_update_profile_and_change_password() -> None:
    repo = _mock_repo()
    user = _make_user(password="OldPassword123")
    service = UserService(repo)

    updated = await service.update_profile(
        user,
        UserProfileUpdateRequest(farm_name="Delta Paddy", farm_size_acres=8.5),
    )
    assert updated.farm_name == "Delta Paddy"
    assert updated.farm_size_acres == 8.5

    with pytest.raises(BadRequestError):
        await service.change_password(
            user,
            ChangePasswordRequest(current_password="WrongPassword", new_password="NewPassword123"),
        )

    msg = await service.change_password(
        user,
        ChangePasswordRequest(current_password="OldPassword123", new_password="NewPassword123"),
    )
    assert "changed" in msg.message.lower()
    assert verify_password("NewPassword123", user.password_hash) is True
