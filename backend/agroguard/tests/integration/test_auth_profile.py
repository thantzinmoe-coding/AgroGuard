"""Real email + password authentication and user profile tests.

Runs against PostgreSQL (`docker compose up -d postgres`).
"""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.core.database import engine
from app.main import app


def test_password_hashing_and_verification():
    hashed = hash_password("Harvest2026!")
    assert hashed.startswith("scrypt$")
    assert "Harvest2026!" not in hashed
    assert verify_password("Harvest2026!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("Harvest2026!", None) is False
    assert verify_password("Harvest2026!", "malformed") is False


@pytest_asyncio.fixture
async def auth_env(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "jwt_secret", SecretStr("test-jwt-secret"))
    monkeypatch.setattr(settings, "environment", "test")

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT password_hash, farm_name FROM users LIMIT 1"))
    except Exception:
        pytest.skip("PostgreSQL with auth/profile user columns (migration 0011) is not available")

    created_emails: list[str] = []

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http, created_emails

    for email in created_emails:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})

    await engine.dispose()


@pytest.mark.asyncio
async def test_full_signup_login_profile_and_password_flows(auth_env):
    client, created_emails = auth_env
    email = f"farmer-{uuid.uuid4().hex[:8]}@example.com"
    created_emails.append(email)

    # 1. Direct signup creates user and issues JWT + profile
    created = await client.post(
        "/api/v1/auth/signup",
        json={"display_name": "Aung Min", "email": email, "password": "FieldPassword123"},
    )
    assert created.status_code == 201, created.text
    auth_body = created.json()
    assert auth_body["email"] == email
    assert auth_body["display_name"] == "Aung Min"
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

    # 3. Direct login with wrong password fails
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # 4. Direct login with right password returns JWT + updated profile
    login_done = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "FieldPassword123"},
    )
    assert login_done.status_code == 200, login_done.text
    login_body = login_done.json()
    assert login_body["access_token"]
    assert login_body["user"]["farm_name"] == "Delta Paddy Plot"
    assert login_body["user"]["last_login_at"] is not None

    # 5. Change password while logged in
    bad_change = await client.post(
        "/api/v1/me/change-password",
        headers=headers,
        json={"current_password": "NotCurrentPassword", "new_password": "NewPassword456"},
    )
    assert bad_change.status_code == 400

    ok_change = await client.post(
        "/api/v1/me/change-password",
        headers=headers,
        json={"current_password": "FieldPassword123", "new_password": "NewPassword456"},
    )
    assert ok_change.status_code == 200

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

    # 6. Removed OTP routes return 404
    signup_payload = {
        "display_name": "X",
        "email": email,
        "password": "FieldPassword123",
    }
    for path, body in (
        ("/api/v1/auth/signup/request-otp", signup_payload),
        ("/api/v1/auth/resend-otp", {"email": email, "purpose": "signup"}),
        ("/api/v1/auth/password-reset/request-otp", {"email": email}),
    ):
        resp = await client.post(path, json=body)
        assert resp.status_code == 404
