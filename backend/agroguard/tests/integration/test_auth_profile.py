"""Real email + password authentication, Redis JWT session rotation/revocation, and profile tests.

Runs against PostgreSQL (`docker compose up -d postgres`) and Redis (`127.0.0.1:6379`).
"""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import engine
from app.core.redis import close_redis_client, get_redis
from app.core.security import hash_password, verify_password
from app.main import app


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("Harvest2026!")
    assert hashed.startswith("scrypt$")
    assert "Harvest2026!" not in hashed
    assert verify_password("Harvest2026!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("Harvest2026!", None) is False
    assert verify_password("Harvest2026!", "malformed") is False


@pytest_asyncio.fixture
async def auth_env(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "jwt_secret", SecretStr("test-jwt-secret"))
    monkeypatch.setattr(settings, "environment", "test")

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT password_hash, farm_name FROM users LIMIT 1"))
    except Exception:
        pytest.skip("PostgreSQL with auth/profile user columns (migration 0011) is not available")

    try:
        await get_redis().ping()
    except Exception:
        pytest.skip("Redis is not available on AGROGUARD_REDIS_URL")

    created_emails: list[str] = []
    created_user_ids: list[int] = []

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http, created_emails, created_user_ids

    redis_client = get_redis()
    for user_id in created_user_ids:
        refresh_set = f"auth:user_refresh_set:{user_id}"
        jtis = await redis_client.smembers(refresh_set)
        keys = [refresh_set, f"auth:user_version:{user_id}"]
        keys.extend(f"auth:refresh:{user_id}:{jti}" for jti in jtis)
        if keys:
            await redis_client.delete(*keys)

    for email in created_emails:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})

    await close_redis_client()
    await engine.dispose()


@pytest.mark.asyncio
async def test_full_signup_login_profile_refresh_logout_and_password_flows(auth_env) -> None:
    client, created_emails, created_user_ids = auth_env
    email = f"farmer-{uuid.uuid4().hex[:8]}@example.com"
    created_emails.append(email)

    # 1. Direct signup creates user and issues access + refresh tokens (stored in Redis)
    created = await client.post(
        "/api/v1/auth/signup",
        json={"display_name": "Aung Min", "email": email, "password": "FieldPassword123"},
    )
    assert created.status_code == 201, created.text
    auth_body = created.json()
    created_user_ids.append(auth_body["user_id"])
    assert auth_body["email"] == email
    assert auth_body["display_name"] == "Aung Min"
    assert auth_body["refresh_token"]
    assert auth_body["expires_in"] > 0
    assert auth_body["user"]["role"] == "farmer"

    # Duplicate signup fails with 409
    dup = await client.post(
        "/api/v1/auth/signup",
        json={"display_name": "Duplicate", "email": email, "password": "FieldPassword123"},
    )
    assert dup.status_code == 409

    # 2. Profile read & update (GET /me, PATCH /me)
    headers = {"Authorization": f"Bearer {auth_body['access_token']}"}
    me = await client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["display_name"] == "Aung Min"

    updated = await client.patch(
        "/api/v1/me",
        headers=headers,
        json={
            "display_name": "U Aung Min",
            "phone": "+95912345678",
            "region": "MMR006",
            "township": "Pathein",
            "farm_name": "Delta Paddy Plot",
            "farm_size_acres": 12.5,
            "primary_crops": "Rice, Black Gram",
            "role": "farmer",
            "bio": "Monsoon paddy grower in Ayeyarwady.",
        },
    )
    assert updated.status_code == 200, updated.text
    prof = updated.json()
    assert prof["display_name"] == "U Aung Min"
    assert prof["farm_name"] == "Delta Paddy Plot"
    assert prof["farm_size_acres"] == 12.5
    assert prof["region"] == "MMR006"

    # 3. Refresh token rotation (single-use in Redis)
    rotated = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": auth_body["refresh_token"]},
    )
    assert rotated.status_code == 200, rotated.text
    rotated_body = rotated.json()
    assert rotated_body["access_token"] != auth_body["access_token"]
    assert rotated_body["refresh_token"] != auth_body["refresh_token"]

    # Replaying the already-rotated refresh token must fail with 401
    replayed = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": auth_body["refresh_token"]},
    )
    assert replayed.status_code == 401

    # 4. Logout blacklists the current access token and revokes its refresh token in Redis
    rotated_headers = {"Authorization": f"Bearer {rotated_body['access_token']}"}
    logged_out = await client.post(
        "/api/v1/auth/logout",
        headers=rotated_headers,
        json={"refresh_token": rotated_body["refresh_token"]},
    )
    assert logged_out.status_code == 200

    assert (await client.get("/api/v1/me", headers=rotated_headers)).status_code == 401
    assert (
        await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": rotated_body["refresh_token"]},
        )
    ).status_code == 401

    # 5. Login with wrong password fails, right password issues two separate device sessions
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    device_a = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "FieldPassword123"},
        )
    ).json()
    device_b = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "FieldPassword123"},
        )
    ).json()
    assert device_a["user"]["farm_name"] == "Delta Paddy Plot"
    assert device_a["user"]["last_login_at"] is not None

    # 6. Logout-all revokes BOTH device A and device B sessions immediately
    logout_all = await client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {device_a['access_token']}"},
    )
    assert logout_all.status_code == 200
    assert (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {device_a['access_token']}"}
        )
    ).status_code == 401
    assert (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {device_b['access_token']}"}
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/auth/refresh", json={"refresh_token": device_b["refresh_token"]}
        )
    ).status_code == 401

    # 7. Change password revokes old tokens and returns fresh rotated tokens
    fresh_login = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "FieldPassword123"},
        )
    ).json()
    old_headers = {"Authorization": f"Bearer {fresh_login['access_token']}"}

    bad_change = await client.post(
        "/api/v1/me/change-password",
        headers=old_headers,
        json={"current_password": "NotCurrentPassword", "new_password": "NewPassword456"},
    )
    assert bad_change.status_code == 400

    ok_change = await client.post(
        "/api/v1/me/change-password",
        headers=old_headers,
        json={"current_password": "FieldPassword123", "new_password": "NewPassword456"},
    )
    assert ok_change.status_code == 200
    changed_body = ok_change.json()
    assert changed_body["access_token"]
    assert changed_body["refresh_token"]

    # Old token before password change is revoked; new rotated token works immediately
    assert (await client.get("/api/v1/me", headers=old_headers)).status_code == 401
    assert (
        await client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {changed_body['access_token']}"}
        )
    ).status_code == 200

    # Old password no longer works, new password succeeds directly
    old_pw_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "FieldPassword123"},
    )
    assert old_pw_login.status_code == 401

    new_pw_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "NewPassword456"},
    )
    assert new_pw_login.status_code == 200, new_pw_login.text
