import json
import os

from app.api.endpoints import predict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

_DEFAULT_CORS_ORIGINS = ["http://localhost:5173"]


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS") or os.getenv("AGROGUARD_CORS_ORIGINS")
    if not raw or not raw.strip():
        return list(_DEFAULT_CORS_ORIGINS)

    text = raw.strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                origins = [str(item).strip() for item in parsed if str(item).strip()]
                return origins or list(_DEFAULT_CORS_ORIGINS)
        except json.JSONDecodeError:
            pass

    origins = [item.strip() for item in text.split(",") if item.strip()]
    return origins or list(_DEFAULT_CORS_ORIGINS)


app = FastAPI(
    title="MyanGlow Plant Disease Detection API",
    version="2.0.0",
    description="Modular 5-Group ASEAN Plant Disease Classification Backend",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Supports both /api/v1/ml/predict and /ml/predict
app.include_router(predict.router, prefix="/api/v1/ml", tags=["Disease Detection (v1)"])
app.include_router(predict.router, prefix="/ml", tags=["Disease Detection"])


@app.get("/health")
@app.get("/api/v1/health")
async def health_check():
    return {"status": "ok", "service": "AgroGuard 5-Group Disease Detection API"}