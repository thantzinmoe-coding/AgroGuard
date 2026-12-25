from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.models.sensor_device import SensorDevice
from app.models.sensor_observation import SensorObservation
from app.repositories.alert_repo import AlertRepository
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.crop_repo import CropRepository
from app.repositories.device_repo import DeviceRepository
from app.repositories.field_repo import FieldRepository
from app.repositories.observation_repo import ObservationRepository
from app.schemas.sensor_observation import (
    IngestObservationRequest,
    ObservationResponse,
    SimulateObservationRequest,
)
from app.services.alerting import AlertService
from app.services.assessment import AssessmentService

logger = logging.getLogger(__name__)

_PLAUSIBLE_RANGES = {
    "temperature": (-10.0, 60.0),
    "humidity": (0.0, 100.0),
    "soil_moisture": (0.0, 100.0),
    "ph": (0.0, 14.0),
    "light": (0.0, 100.0),
}

_SCENARIO_VALUES = {
    "dry_soil": {
        "temperature": 32.0,
        "humidity": 45.0,
        "soil_moisture": 15.0,
        "ph": 6.5,
        "light": 90.0,
    },
    "heat_stress": {
        "temperature": 42.0,
        "humidity": 30.0,
        "soil_moisture": 30.0,
        "ph": 6.8,
        "light": 95.0,
    },
    "ideal": {
        "temperature": 26.0,
        "humidity": 65.0,
        "soil_moisture": 60.0,
        "ph": 6.5,
        "light": 75.0,
    },
    "waterlogged": {
        "temperature": 28.0,
        "humidity": 85.0,
        "soil_moisture": 95.0,
        "ph": 5.8,
        "light": 50.0,
    },
    "cold_snap": {
        "temperature": 8.0,
        "humidity": 75.0,
        "soil_moisture": 70.0,
        "ph": 6.2,
        "light": 40.0,
    },
}


def validate_reading(field: str, value: float | None) -> float | None:
    if value is None:
        return None
    lo, hi = _PLAUSIBLE_RANGES[field]
    if not (lo <= value <= hi):
        raise ValidationError(f"{field} value {value} is outside plausible range [{lo}, {hi}]")
    return value


def validate_observation(payload: IngestObservationRequest) -> None:
    for field in ("temperature", "humidity", "soil_moisture", "ph", "light"):
        validate_reading(field, getattr(payload, field))


def simulate_scenario(device: SensorDevice, scenario: str) -> IngestObservationRequest:
    values = _SCENARIO_VALUES.get(scenario)
    if not values:
        raise BadRequestError(
            f"Unknown scenario '{scenario}'. Choose from: {list(_SCENARIO_VALUES.keys())}"
        )
    return IngestObservationRequest(
        device_id=device.id,
        event_id=f"sim_{scenario}_{datetime.now(UTC).isoformat()}",
        **values,
    )


async def check_stale(device: SensorDevice) -> bool:
    if device.last_seen_at is None:
        return False
    stale_threshold = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=30)
    last_seen = device.last_seen_at.replace(tzinfo=None)
    return last_seen < stale_threshold


async def _bridge_to_agriquill(payload: IngestObservationRequest) -> None:
    settings = get_settings()
    if settings.agriquill_bridge_token is None:
        return
    values = {
        key: value
        for key, value in (
            ("temperature_c", payload.temperature),
            ("humidity_pct", payload.humidity),
        )
        if value is not None
    }
    if not values:
        return
    moment = payload.recorded_at or datetime.now(UTC)
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                f"{settings.agriquill_api_url}/api/v1/agriquill/telemetry/readings",
                json={
                    "device_id": f"agroguard:{payload.device_id}",
                    "observed_at": moment.isoformat(),
                    "values": values,
                    "reporter": settings.agriquill_bridge_reporter,
                },
                headers={
                    "X-AgriQuill-Write-Token": settings.agriquill_bridge_token.get_secret_value()
                },
            )
            response.raise_for_status()
    except httpx.HTTPError:
        logger.warning(
            "AgriQill telemetry bridge failed for device %s", payload.device_id, exc_info=True
        )


class ObservationService:
    def __init__(
        self,
        device_repo: DeviceRepository,
        observation_repo: ObservationRepository,
        field_repo: FieldRepository,
        assessment_service: AssessmentService,
    ) -> None:
        self.device_repo = device_repo
        self.observation_repo = observation_repo
        self.field_repo = field_repo
        self.assessment_service = assessment_service

    async def ingest_observation(
        self, payload: IngestObservationRequest
    ) -> ObservationResponse:
        device = await self.device_repo.get_by_id(payload.device_id)
        if not device:
            raise NotFoundError("Device not found")

        existing = await self.observation_repo.get_by_event_id(payload.event_id)
        if existing is not None:
            raise ConflictError(f"Observation with event_id '{payload.event_id}' already exists")

        validate_observation(payload)

        observation = SensorObservation(
            device_id=payload.device_id,
            event_id=payload.event_id,
            temperature=payload.temperature,
            humidity=payload.humidity,
            soil_moisture=payload.soil_moisture,
            ph=payload.ph,
            light=payload.light,
            recorded_at=payload.recorded_at or datetime.now(UTC),
        )
        self.observation_repo.add(observation)
        device.last_seen_at = datetime.now(UTC)
        device.is_stale = False

        await self.observation_repo.commit()
        await self.observation_repo.refresh(observation)

        field = await self.field_repo.get_by_id(device.field_id)
        assessment = None
        delivery = None
        if field:
            assessment, _, delivery = await self.assessment_service.recompute_assessment(field)

        await _bridge_to_agriquill(payload)

        return ObservationResponse(
            id=observation.id,
            device_id=observation.device_id,
            event_id=observation.event_id,
            temperature=observation.temperature,
            humidity=observation.humidity,
            soil_moisture=observation.soil_moisture,
            ph=observation.ph,
            light=observation.light,
            recorded_at=observation.recorded_at,
            health_score=assessment.health_score if assessment else None,
            assessment_status=assessment.status if assessment else None,
            alert_status=delivery.status if delivery else None,
        )

    async def simulate_observation(
        self, request: SimulateObservationRequest
    ) -> ObservationResponse:
        device = await self.device_repo.get_by_id(request.device_id)
        if not device:
            raise NotFoundError("Device not found")
        simulated = simulate_scenario(device, request.scenario)
        return await self.ingest_observation(simulated)


async def ingest_observation(
    session: AsyncSession,
    payload: IngestObservationRequest,
) -> ObservationResponse:
    device_repo = DeviceRepository(session)
    observation_repo = ObservationRepository(session)
    field_repo = FieldRepository(session)
    assessment_service = AssessmentService(
        assessment_repo=AssessmentRepository(session),
        device_repo=device_repo,
        crop_repo=CropRepository(session),
        observation_repo=observation_repo,
        field_repo=field_repo,
        alert_service=AlertService(AlertRepository(session)),
    )
    service = ObservationService(
        device_repo=device_repo,
        observation_repo=observation_repo,
        field_repo=field_repo,
        assessment_service=assessment_service,
    )
    return await service.ingest_observation(payload)
