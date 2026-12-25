"""Integration tests for the 5-Group Plant Disease Detection FastAPI routes."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_health_endpoints(async_client: AsyncClient) -> None:
    for path in ("/health", "/api/v1/health"):
        resp = await async_client.get(path)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    live = await async_client.get("/health/live")
    assert live.status_code == 200
    assert live.json() == {"status": "ok"}

    ready = await async_client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["available_groups"] >= 1


async def test_groups_lists_all_five_groups(async_client: AsyncClient) -> None:
    resp = await async_client.get("/api/v1/ml/groups")
    assert resp.status_code == 200
    groups = resp.json()["groups"]
    assert len(groups) == 5
    assert all(group["available"] for group in groups)


async def test_predict_rejects_unsupported_content_type(async_client: AsyncClient) -> None:
    resp = await async_client.post(
        "/api/v1/ml/predict",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400
    assert "Unsupported image format" in resp.json()["detail"]
