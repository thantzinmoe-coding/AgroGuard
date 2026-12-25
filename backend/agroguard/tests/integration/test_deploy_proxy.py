import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from sqlalchemy.engine import make_url

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from deploy.proxy import create_proxy_app, select_upstream  # noqa: E402

from app.core.database import make_async_database_url, make_sync_database_url  # noqa: E402


def test_make_sync_database_url_normalizes_managed_postgres() -> None:
    neon_url = (
        "postgresql://user:pass%40word@ep-cool-123.us-east-2.aws.neon.tech/"
        "neondb?sslmode=require&channel_binding=require"
    )
    sync_url = make_sync_database_url(neon_url)
    parsed = make_url(sync_url)

    assert parsed.drivername == "postgresql+psycopg"
    assert parsed.password == "pass@word"
    assert parsed.query["sslmode"] == "require"
    assert parsed.query["channel_binding"] == "require"

    for variant in ("postgres://u:p@h/db", "postgresql+psycopg2://u:p@h/db"):
        assert make_sync_database_url(variant).startswith("postgresql+psycopg://")


def test_make_async_database_url_strips_channel_binding_and_maps_sslmode() -> None:
    neon_url = (
        "postgresql://user:secret@ep-cool-123.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    async_url = make_async_database_url(neon_url)

    assert async_url.drivername == "postgresql+asyncpg"
    assert "channel_binding" not in async_url.query
    assert "sslmode" not in async_url.query
    assert async_url.query["ssl"] == "require"


def test_database_url_helpers_reject_non_postgres() -> None:
    with pytest.raises(ValueError, match="PostgreSQL"):
        make_sync_database_url("sqlite:///./local.db")
    with pytest.raises(ValueError, match="PostgreSQL"):
        make_async_database_url("mysql://user:pass@localhost/db")


def test_select_upstream_routes_ml_and_api_paths() -> None:
    api_url = "http://127.0.0.1:8000"
    disease_url = "http://127.0.0.1:8001"

    assert select_upstream("/api/v1/ml", api_url, disease_url) == ("disease", disease_url)
    assert select_upstream("/api/v1/ml/groups", api_url, disease_url) == ("disease", disease_url)
    assert select_upstream("/ml/predict", api_url, disease_url) == ("disease", disease_url)
    assert select_upstream("/ml", api_url, disease_url) == ("disease", disease_url)

    assert select_upstream("/api/v1/auth/login", api_url, disease_url) == ("api", api_url)
    assert select_upstream("/api/v1/chat", api_url, disease_url) == ("api", api_url)
    assert select_upstream("/api/v1/ml_extra", api_url, disease_url) == ("api", api_url)


@pytest.mark.asyncio
async def test_proxy_routes_requests_and_streams_sse() -> None:
    captured: list[tuple[str, str, str, str | None, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        host_port = f"{request.url.host}:{request.url.port}"
        target = f"{request.url.scheme}://{host_port}{request.url.raw_path.decode()}"
        captured.append(
            (
                request.method,
                target,
                request.headers.get("accept-encoding", ""),
                request.headers.get("authorization"),
                request.content,
            )
        )
        if host_port == "api.internal:8000" and request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if host_port == "disease.internal:8001" and request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if host_port == "disease.internal:8001" and request.url.path == "/api/v1/ml/groups":
            return httpx.Response(200, json={"groups": ["Group_1"]})
        if host_port == "api.internal:8000" and request.url.path == "/api/v1/auth/login":
            return httpx.Response(
                200,
                json={"access_token": "tok"},
                headers={"x-upstream": "api"},
            )
        if host_port == "api.internal:8000" and request.url.path == "/api/v1/chat":
            chunks = [b"data: chunk1\n\n", b"data: chunk2\n\n"]
            return httpx.Response(
                200,
                stream=httpx.ByteStream(b"".join(chunks)),
                headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
            )
        return httpx.Response(404, json={"detail": "not found"})

    proxy_app = create_proxy_app(
        api_url="http://api.internal:8000",
        disease_url="http://disease.internal:8001",
        transport=httpx.MockTransport(handler),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=proxy_app),
        base_url="http://proxy.test",
    ) as client:
        root_resp = await client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.json()["service"] == "AgroGuard Combined Backend"

        health_resp = await client.get("/health")
        assert health_resp.status_code == 200
        assert health_resp.json() == {"status": "ok", "api": "ok", "disease_api": "ok"}

        ml_resp = await client.get("/api/v1/ml/groups")
        assert ml_resp.status_code == 200
        assert ml_resp.json() == {"groups": ["Group_1"]}

        login_resp = await client.post(
            "/api/v1/auth/login?next=1",
            headers={"authorization": "Bearer abc"},
            json={"email": "a@example.com"},
        )
        assert login_resp.status_code == 200
        assert login_resp.headers["x-upstream"] == "api"
        assert login_resp.json() == {"access_token": "tok"}

        chat_resp = await client.post("/api/v1/chat", json={"message": "hi"})
        assert chat_resp.status_code == 200
        assert "text/event-stream" in chat_resp.headers["content-type"]
        assert chat_resp.text == "data: chunk1\n\ndata: chunk2\n\n"

    assert (
        "GET",
        "http://disease.internal:8001/api/v1/ml/groups",
        "identity",
        None,
        b"",
    ) in captured
    login_calls = [c for c in captured if "auth/login" in c[1]]
    assert len(login_calls) == 1
    assert login_calls[0][1] == "http://api.internal:8000/api/v1/auth/login?next=1"
    assert login_calls[0][3] == "Bearer abc"
    assert json.loads(login_calls[0][4]) == {"email": "a@example.com"}


@pytest.mark.asyncio
async def test_proxy_health_returns_503_when_upstream_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.internal":
            return httpx.Response(200, json={"status": "ok"})
        raise httpx.ConnectError("connection refused", request=request)

    proxy_app = create_proxy_app(
        api_url="http://api.internal:8000",
        disease_url="http://disease.internal:8001",
        transport=httpx.MockTransport(handler),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=proxy_app),
        base_url="http://proxy.test",
    ) as client:
        health_resp = await client.get("/health")
        assert health_resp.status_code == 503
        assert health_resp.json() == {
            "status": "degraded",
            "api": "ok",
            "disease_api": "unreachable",
        }


def _eval_disease_cors(env_updates: dict[str, str | None]) -> list[str]:
    plant_dir = REPO_ROOT / "plant_disease_detection"
    env = os.environ.copy()
    env.pop("CORS_ORIGINS", None)
    env.pop("AGROGUARD_CORS_ORIGINS", None)
    for key, value in env_updates.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    env["PYTHONPATH"] = str(plant_dir / "src")

    script = (
        "import json; from app.main import _parse_cors_origins; "
        "print(json.dumps(_parse_cors_origins()))"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=plant_dir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout.strip())


def test_disease_api_parse_cors_origins() -> None:
    assert _eval_disease_cors({}) == ["http://localhost:5173"]
    assert _eval_disease_cors(
        {"CORS_ORIGINS": '["https://agroguard.pages.dev", "http://localhost:5173"]'}
    ) == ["https://agroguard.pages.dev", "http://localhost:5173"]
    assert _eval_disease_cors(
        {"AGROGUARD_CORS_ORIGINS": "https://a.pages.dev, https://b.pages.dev"}
    ) == ["https://a.pages.dev", "https://b.pages.dev"]
