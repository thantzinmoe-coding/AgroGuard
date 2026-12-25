from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.crop_explanation import router as crop_explanation_router
from app.api.v1.crop_suggestion import router as crop_suggestion_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.disease import router as disease_router
from app.api.v1.disease_advice import router as disease_advice_router
from app.api.v1.health import router as health_router
from app.api.v1.health_updates import router as health_updates_router
from app.api.v1.location_weather import router as location_weather_router
from app.api.v1.mcp import router as mcp_router
from app.api.v1.ndvi import router as ndvi_router
from app.api.v1.photos import router as photos_router
from app.api.v1.regions import router as regions_router

api_router = APIRouter()
api_router.include_router(analytics_router)
api_router.include_router(auth_router)
api_router.include_router(chat_router)
api_router.include_router(crop_explanation_router)
api_router.include_router(crop_suggestion_router)
api_router.include_router(dashboard_router)
api_router.include_router(disease_router)
api_router.include_router(disease_advice_router)
api_router.include_router(health_router)
api_router.include_router(health_updates_router)
api_router.include_router(location_weather_router)
api_router.include_router(mcp_router)
api_router.include_router(ndvi_router)
api_router.include_router(photos_router)
api_router.include_router(regions_router)
