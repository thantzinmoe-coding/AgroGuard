"""Shared FastAPI Depends() providers for auth, DB sessions, and domain services."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.exceptions import AppError, UnauthorizedError
from app.core.security import (
    extract_bearer_token,
    verify_review_token,
    verify_service_key,
    verify_token,
)
from app.models.user import User
from app.repositories.alert_repo import AlertRepository
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.billing_repo import BillingRepository
from app.repositories.chat_repo import ChatRepository
from app.repositories.crop_repo import CropRepository
from app.repositories.device_repo import DeviceRepository
from app.repositories.export_lot_repo import ExportLotRepository
from app.repositories.field_repo import FieldRepository
from app.repositories.growth_repo import GrowthRepository
from app.repositories.health_update_repo import HealthUpdateRepository
from app.repositories.observation_repo import ObservationRepository
from app.repositories.region_repo import RegionRepository
from app.repositories.user_repo import UserRepository
from app.services.alerting import AlertService
from app.services.assessment import AssessmentService
from app.services.billing_service import BillingService
from app.services.chat_service import ChatService
from app.services.crop_service import CropService
from app.services.dashboard_service import DashboardService
from app.services.demo_service import DemoService
from app.services.device_service import DeviceService
from app.services.export_quality_service import ExportQualityService
from app.services.field_service import FieldService
from app.services.growth_sim import GrowthService
from app.services.health_update_service import HealthUpdateService
from app.services.observation import ObservationService
from app.services.photo_service import PhotoService
from app.services.region_service import RegionService
from app.services.user_service import UserService
from app.services.water_forecast import WaterForecastService
from app.services.water_scenario_service import WaterScenarioService
from app.services.water_weather_service import WaterWeatherService

REVIEW_TOKEN_HEADER = "X-AgroGuard-Review-Token"

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]


async def get_current_user(
    session: DbSessionDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    token = extract_bearer_token(authorization)
    if not token:
        raise UnauthorizedError("Sign in required.")
    user_id = verify_token(token)
    user = await UserRepository(session).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Unknown user.")
    return user


async def get_optional_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> int | None:
    token = extract_bearer_token(authorization)
    if not token:
        return None
    try:
        return verify_token(token)
    except AppError:
        return None


async def require_service_key(
    x_service_key: Annotated[str | None, Header()] = None,
) -> None:
    verify_service_key(x_service_key)


async def require_reviewer(
    token: Annotated[str | None, Header(alias=REVIEW_TOKEN_HEADER)] = None,
) -> None:
    verify_review_token(token)


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OptionalUserIdDep = Annotated[int | None, Depends(get_optional_user_id)]
ServiceKeyDep = Annotated[None, Depends(require_service_key)]
ReviewerDep = Annotated[None, Depends(require_reviewer)]


# --- Service providers ---------------------------------------------------


def get_user_service(session: DbSessionDep) -> UserService:
    return UserService(UserRepository(session))


def get_billing_service(session: DbSessionDep) -> BillingService:
    return BillingService(BillingRepository(session))


def get_alert_service(session: DbSessionDep) -> AlertService:
    return AlertService(AlertRepository(session))


def get_assessment_service(session: DbSessionDep) -> AssessmentService:
    return AssessmentService(
        assessment_repo=AssessmentRepository(session),
        device_repo=DeviceRepository(session),
        crop_repo=CropRepository(session),
        observation_repo=ObservationRepository(session),
        field_repo=FieldRepository(session),
        alert_service=AlertService(AlertRepository(session)),
    )


def get_field_service(session: DbSessionDep) -> FieldService:
    return FieldService(
        field_repo=FieldRepository(session),
        crop_repo=CropRepository(session),
    )


def get_region_service(session: DbSessionDep) -> RegionService:
    return RegionService(RegionRepository(session))


def get_crop_service(session: DbSessionDep) -> CropService:
    return CropService(
        crop_repo=CropRepository(session),
        field_repo=FieldRepository(session),
    )


def get_device_service(session: DbSessionDep) -> DeviceService:
    return DeviceService(DeviceRepository(session))


def get_observation_service(session: DbSessionDep) -> ObservationService:
    device_repo = DeviceRepository(session)
    observation_repo = ObservationRepository(session)
    field_repo = FieldRepository(session)
    return ObservationService(
        device_repo=device_repo,
        observation_repo=observation_repo,
        field_repo=field_repo,
        assessment_service=AssessmentService(
            assessment_repo=AssessmentRepository(session),
            device_repo=device_repo,
            crop_repo=CropRepository(session),
            observation_repo=observation_repo,
            field_repo=field_repo,
            alert_service=AlertService(AlertRepository(session)),
        ),
    )


def get_growth_service(session: DbSessionDep) -> GrowthService:
    return GrowthService(
        growth_repo=GrowthRepository(session),
        field_repo=FieldRepository(session),
        alert_repo=AlertRepository(session),
        assessment_repo=AssessmentRepository(session),
        device_repo=DeviceRepository(session),
        observation_repo=ObservationRepository(session),
    )


def get_demo_service(session: DbSessionDep) -> DemoService:
    return DemoService(
        field_repo=FieldRepository(session),
        growth_service=get_growth_service(session),
        observation_service=get_observation_service(session),
    )


def get_export_quality_service(session: DbSessionDep) -> ExportQualityService:
    return ExportQualityService(
        export_lot_repo=ExportLotRepository(session),
        field_repo=FieldRepository(session),
        observation_repo=ObservationRepository(session),
        assessment_repo=AssessmentRepository(session),
    )


def get_water_forecast_service(session: DbSessionDep) -> WaterForecastService:
    return WaterForecastService(
        field_repo=FieldRepository(session),
        observation_repo=ObservationRepository(session),
    )


def get_water_scenario_service(session: DbSessionDep) -> WaterScenarioService:
    return WaterScenarioService(FieldRepository(session))


def get_water_weather_service(session: DbSessionDep) -> WaterWeatherService:
    return WaterWeatherService(FieldRepository(session))


def get_stateless_water_weather_service() -> WaterWeatherService:
    return WaterWeatherService(field_repo=None)


def get_chat_service() -> ChatService:
    return ChatService(ChatRepository())


def get_health_update_service() -> HealthUpdateService:
    return HealthUpdateService(HealthUpdateRepository())


def get_photo_service() -> PhotoService:
    return PhotoService(HealthUpdateRepository())


def get_dashboard_service() -> DashboardService:
    return DashboardService(HealthUpdateRepository())


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
BillingServiceDep = Annotated[BillingService, Depends(get_billing_service)]
AlertServiceDep = Annotated[AlertService, Depends(get_alert_service)]
AssessmentServiceDep = Annotated[AssessmentService, Depends(get_assessment_service)]
FieldServiceDep = Annotated[FieldService, Depends(get_field_service)]
RegionServiceDep = Annotated[RegionService, Depends(get_region_service)]
CropServiceDep = Annotated[CropService, Depends(get_crop_service)]
DeviceServiceDep = Annotated[DeviceService, Depends(get_device_service)]
ObservationServiceDep = Annotated[ObservationService, Depends(get_observation_service)]
GrowthServiceDep = Annotated[GrowthService, Depends(get_growth_service)]
DemoServiceDep = Annotated[DemoService, Depends(get_demo_service)]
ExportQualityServiceDep = Annotated[ExportQualityService, Depends(get_export_quality_service)]
WaterForecastServiceDep = Annotated[WaterForecastService, Depends(get_water_forecast_service)]
WaterScenarioServiceDep = Annotated[WaterScenarioService, Depends(get_water_scenario_service)]
WaterWeatherServiceDep = Annotated[WaterWeatherService, Depends(get_water_weather_service)]
StatelessWaterWeatherServiceDep = Annotated[
    WaterWeatherService, Depends(get_stateless_water_weather_service)
]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
HealthUpdateServiceDep = Annotated[HealthUpdateService, Depends(get_health_update_service)]
PhotoServiceDep = Annotated[PhotoService, Depends(get_photo_service)]
DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]
