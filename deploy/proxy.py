import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

_HOP_BY_HOP_REQUEST_HEADERS = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "accept-encoding",
    }
)

_HOP_BY_HOP_RESPONSE_HEADERS = frozenset(
    {
        "connection",
        "keep-alive",
        "transfer-encoding",
        "content-length",
        "content-encoding",
    }
)

_PROXY_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


def select_upstream(path: str, api_url: str, disease_url: str) -> tuple[str, str]:
    normalized = path if path.startswith("/") else f"/{path}"
    if (
        normalized in ("/api/v1/ml", "/ml")
        or normalized.startswith(("/api/v1/ml/", "/ml/"))
    ):
        return ("disease", disease_url.rstrip("/"))
    return ("api", api_url.rstrip("/"))


def _build_client(transport: httpx.AsyncBaseTransport | None) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=180.0, write=60.0, pool=10.0),
        follow_redirects=False,
        transport=transport,
    )


async def _get_client(app: Starlette, transport: httpx.AsyncBaseTransport | None) -> httpx.AsyncClient:
    client = getattr(app.state, "http_client", None)
    if client is None or client.is_closed:
        client = _build_client(transport)
        app.state.http_client = client
    return client


async def _probe_upstream(client: httpx.AsyncClient, url: str) -> str:
    try:
        resp = await client.get(f"{url}/health", timeout=3.0)
        return "ok" if resp.status_code == 200 else f"http_{resp.status_code}"
    except httpx.HTTPError:
        return "unreachable"


def create_proxy_app(
    api_url: str | None = None,
    disease_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Starlette:
    resolved_api = (
        api_url or os.getenv("AGROGUARD_API_INTERNAL_URL", "http://127.0.0.1:8000")
    ).rstrip("/")
    resolved_disease = (
        disease_url or os.getenv("DISEASE_API_INTERNAL_URL", "http://127.0.0.1:8001")
    ).rstrip("/")

    @asynccontextmanager
    async def lifespan(application: Starlette) -> AsyncIterator[None]:
        application.state.http_client = _build_client(transport)
        try:
            yield
        finally:
            client = getattr(application.state, "http_client", None)
            if client is not None and not client.is_closed:
                await client.aclose()

    async def root(_: Request) -> JSONResponse:
        return JSONResponse(
            {
                "service": "AgroGuard Combined Backend",
                "status": "ok",
                "health": "/health",
                "docs": "/docs",
            }
        )

    async def health(request: Request) -> JSONResponse:
        client = await _get_client(request.app, transport)
        api_status, disease_status = await asyncio.gather(
            _probe_upstream(client, resolved_api),
            _probe_upstream(client, resolved_disease),
        )
        ok = api_status == "ok" and disease_status == "ok"
        return JSONResponse(
            {
                "status": "ok" if ok else "degraded",
                "api": api_status,
                "disease_api": disease_status,
            },
            status_code=200 if ok else 503,
        )

    async def proxy_request(request: Request) -> Response:
        client = await _get_client(request.app, transport)
        _, base_url = select_upstream(request.url.path, resolved_api, resolved_disease)
        target_url = f"{base_url}{request.url.path}"
        if request.url.query:
            target_url = f"{target_url}?{request.url.query}"

        forward_headers = [
            (key, value)
            for key, value in request.headers.items()
            if key.lower() not in _HOP_BY_HOP_REQUEST_HEADERS
        ]
        # Force identity encoding internally so SSE streams are not gzip-buffered.
        forward_headers.append(("accept-encoding", "identity"))

        body = b"" if request.method in ("GET", "HEAD") else await request.body()
        req = client.build_request(
            method=request.method,
            url=target_url,
            headers=forward_headers,
            content=body if request.method not in ("GET", "HEAD") else None,
        )

        try:
            upstream = await client.send(req, stream=True)
        except httpx.RequestError:
            return JSONResponse(
                {"detail": "Internal upstream service unavailable."},
                status_code=502,
            )

        response = StreamingResponse(
            upstream.aiter_bytes(),
            status_code=upstream.status_code,
            background=BackgroundTask(upstream.aclose),
        )
        for key, value in upstream.headers.multi_items():
            if key.lower() not in _HOP_BY_HOP_RESPONSE_HEADERS:
                response.headers.append(key, value)
        return response

    routes = [
        Route("/", endpoint=root, methods=["GET", "HEAD"]),
        Route("/health", endpoint=health, methods=["GET", "HEAD"]),
        Route("/{path:path}", endpoint=proxy_request, methods=_PROXY_METHODS),
    ]
    return Starlette(routes=routes, lifespan=lifespan)


app = create_proxy_app()
