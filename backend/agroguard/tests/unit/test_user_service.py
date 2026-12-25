"""Fast unit tests for UserService with mocked UserRepository and Redis TokenRepository."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    UnauthorizedError,
)
from app.core.security import (
    decode_token,
    hash_password,
    sign_access_token,
    sign_refresh_token,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    SignupRequest,
    UserProfileUpdateRequest,
)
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


def _mock_user_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.get_by_id = AsyncMock(return_value=None)
    repo.get_by_email = AsyncMock(return_value=None)
    repo.add = AsyncMock()
    repo.commit = AsyncMock()
    repo.rollback = AsyncMock()
    repo.refresh = AsyncMock()
    return repo


def _mock_token_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.get_user_token_version = AsyncMock(return_value=0)
    repo.store_refresh_token = AsyncMock()
    repo.consume_refresh_token = AsyncMock(return_value=True)
    repo.revoke_refresh_token = AsyncMock()
    repo.blacklist_access_token = AsyncMock()
    repo.is_access_token_revoked = AsyncMock(return_value=False)
    repo.revoke_all_user_tokens = AsyncMock(return_value=1)
    return repo


async def test_signup_issues_access_and_refresh_tokens_in_redis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    user_repo = _mock_user_repo()
    token_repo = _mock_token_repo()

    async def fake_add(user: User) -> User:
        user.id = 42
        user.role = "farmer"
        user.created_at = datetime.now(UTC)
        user.updated_at = user.created_at
        return user

    user_repo.add.side_effect = fake_add
    service = UserService(user_repo, token_repo)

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
    assert res.refresh_token
    assert res.expires_in > 0
    user_repo.commit.assert_awaited_once()
    token_repo.store_refresh_token.assert_awaited_once()
    assert decode_token(res.access_token, expected_type="access").user_id == 42
    assert decode_token(res.refresh_token, expected_type="refresh").user_id == 42


async def test_signup_rejects_duplicate_email() -> None:
    user_repo = _mock_user_repo()
    user_repo.get_by_email.return_value = _make_user()
    service = UserService(user_repo, _mock_token_repo())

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
    user_repo = _mock_user_repo()
    token_repo = _mock_token_repo()
    user_repo.get_by_email.return_value = _make_user(password="Correct123!")
    service = UserService(user_repo, token_repo)

    ok = await service.login(LoginRequest(email="farmer@example.com", password="Correct123!"))
    assert ok.user_id == 1
    assert ok.refresh_token
    token_repo.store_refresh_token.assert_awaited_once()

    with pytest.raises(UnauthorizedError):
        await service.login(LoginRequest(email="farmer@example.com", password="WrongPassword!"))


async def test_refresh_session_rotates_tokens_and_rejects_reuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    user_repo = _mock_user_repo()
    token_repo = _mock_token_repo()
    user = _make_user(user_id=7)
    user_repo.get_by_id.return_value = user
    service = UserService(user_repo, token_repo)

    old_refresh, old_payload = sign_refresh_token(7, "Aung", version=0)
    rotated = await service.refresh_session(RefreshTokenRequest(refresh_token=old_refresh))
    assert rotated.user_id == 7
    assert rotated.refresh_token != old_refresh
    token_repo.consume_refresh_token.assert_awaited_once_with(user_id=7, jti=old_payload.jti)
    token_repo.store_refresh_token.assert_awaited_once()

    # Reusing a consumed refresh token must fail
    token_repo.consume_refresh_token.return_value = False
    with pytest.raises(UnauthorizedError):
        await service.refresh_session(RefreshTokenRequest(refresh_token=old_refresh))

    # Passing an access token instead of a refresh token must fail
    access_token, _ = sign_access_token(7, "Aung", version=0)
    with pytest.raises(UnauthorizedError):
        await service.refresh_session(RefreshTokenRequest(refresh_token=access_token))


async def test_logout_and_logout_all_revoke_tokens_in_redis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    token_repo = _mock_token_repo()
    service = UserService(_mock_user_repo(), token_repo)

    _, access_payload = sign_access_token(5, "Aung")
    refresh_jwt, refresh_payload = sign_refresh_token(5, "Aung")

    res = await service.logout(access_payload, LogoutRequest(refresh_token=refresh_jwt))
    assert "signed out" in res.message.lower()
    token_repo.blacklist_access_token.assert_awaited_once()
    token_repo.revoke_refresh_token.assert_awaited_once_with(user_id=5, jti=refresh_payload.jti)

    res_all = await service.logout_all(access_payload)
    assert "all sessions" in res_all.message.lower()
    token_repo.revoke_all_user_tokens.assert_awaited_once()


async def test_update_profile_and_change_password_revokes_prior_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "jwt_secret", SecretStr("unit-secret"))
    user_repo = _mock_user_repo()
    token_repo = _mock_token_repo()
    user = _make_user(password="OldPassword123")
    service = UserService(user_repo, token_repo)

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

    _, current_payload = sign_access_token(user.id, user.display_name, version=0)
    res = await service.change_password(
        user,
        ChangePasswordRequest(current_password="OldPassword123", new_password="NewPassword123"),
        current_token=current_payload,
    )
    assert "changed" in res.message.lower()
    assert verify_password("NewPassword123", user.password_hash) is True
    token_repo.revoke_all_user_tokens.assert_awaited_once()
    new_access_payload = decode_token(res.access_token, expected_type="access")
    assert new_access_payload.version == 1
