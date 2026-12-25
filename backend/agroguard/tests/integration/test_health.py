import pytest
from httpx import ASGITransport, AsyncClient

from app.api import health as health_api
from app.main import app


@pytest.mark.asyncio
async def test_liveness_compat() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "x-request-id" in response.headers


@pytest.mark.asyncio
async def test_health_live() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_health_ready_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ok_probe() -> tuple[bool, str]:
        return True, "ok"

    monkeypatch.setattr(health_api, "check_database_ready", ok_probe)
    monkeypatch.setattr(health_api, "check_mongo_ready", ok_probe)
    monkeypatch.setattr(health_api, "check_redis_ready", ok_probe)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "mongo": "ok", "redis": "ok"},
    }


@pytest.mark.asyncio
async def test_health_ready_degraded_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ok_probe() -> tuple[bool, str]:
        return True, "ok"

    async def redis_down() -> tuple[bool, str]:
        return False, "unavailable: ConnectionError"

    monkeypatch.setattr(health_api, "check_database_ready", ok_probe)
    monkeypatch.setattr(health_api, "check_mongo_ready", ok_probe)
    monkeypatch.setattr(health_api, "check_redis_ready", redis_down)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {
            "postgres": "ok",
            "mongo": "ok",
            "redis": "unavailable: ConnectionError",
        },
    }


@pytest.mark.asyncio
async def test_versioned_health() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "serviceName": "AgroGuard API",
        "version": "0.1.0",
        "environment": "development",
    }
