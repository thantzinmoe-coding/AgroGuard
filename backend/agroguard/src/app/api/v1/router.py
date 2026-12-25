from fastapi import APIRouter

from app.api.v1.alerts import router as alerts_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.billing import router as billing_router
from app.api.v1.chat import router as chat_router
from app.api.v1.council import router as council_router
from app.api.v1.crop_explanation import router as crop_explanation_router
from app.api.v1.crop_profiles import router as crop_profiles_router
from app.api.v1.crop_suggestion import router as crop_suggestion_router
from app.api.v1.crop_suitability import router as crop_suitability_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.demo import router as demo_router
from app.api.v1.devices import router as devices_router
from app.api.v1.disease import router as disease_router
from app.api.v1.disease_advice import router as disease_advice_router
from app.api.v1.eu_export_quality import router as eu_export_quality_router
from app.api.v1.export_quality import router as export_quality_router
from app.api.v1.fields import router as fields_router
from app.api.v1.growth import router as growth_router
from app.api.v1.health import router as health_router
from app.api.v1.health_updates import router as health_updates_router
from app.api.v1.location_weather import router as location_weather_router
from app.api.v1.mcp import router as mcp_router
from app.api.v1.ndvi import router as ndvi_router
from app.api.v1.observations import router as observations_router
from app.api.v1.photos import router as photos_router
from app.api.v1.regions import router as regions_router
from app.api.v1.water_advisory import router as water_advisory_router
from app.api.v1.water_forecast import router as water_forecast_router
from app.api.v1.water_irrigation import router as water_irrigation_router
from app.api.v1.water_scenario import router as water_scenario_router
from app.api.v1.water_weather import router as water_weather_router

api_router = APIRouter()
api_router.include_router(analytics_router)
api_router.include_router(assessments_router)
api_router.include_router(alerts_router)
api_router.include_router(auth_router)
api_router.include_router(billing_router)
api_router.include_router(chat_router)
api_router.include_router(crop_explanation_router)
api_router.include_router(crop_profiles_router)
api_router.include_router(crop_suggestion_router)
api_router.include_router(crop_suitability_router)
api_router.include_router(dashboard_router)
api_router.include_router(demo_router)
api_router.include_router(devices_router)
api_router.include_router(disease_router)
api_router.include_router(disease_advice_router)
api_router.include_router(export_quality_router)
api_router.include_router(eu_export_quality_router)
api_router.include_router(fields_router)
api_router.include_router(growth_router)
api_router.include_router(health_router)
api_router.include_router(health_updates_router)
api_router.include_router(location_weather_router)
api_router.include_router(mcp_router)
api_router.include_router(ndvi_router)
api_router.include_router(photos_router)
api_router.include_router(observations_router)
api_router.include_router(regions_router)
api_router.include_router(water_advisory_router)
api_router.include_router(water_forecast_router)
api_router.include_router(water_irrigation_router)
api_router.include_router(water_scenario_router)
api_router.include_router(water_weather_router)
api_router.include_router(council_router)
