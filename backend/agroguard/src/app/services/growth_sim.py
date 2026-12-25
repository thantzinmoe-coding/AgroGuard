from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.field import Field
from app.models.growth_simulation import GrowthSimulation
from app.models.growth_simulation_event import GrowthEvent
from app.repositories.alert_repo import AlertRepository
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.device_repo import DeviceRepository
from app.repositories.field_repo import FieldRepository
from app.repositories.growth_repo import GrowthRepository
from app.repositories.observation_repo import ObservationRepository
from app.schemas.growth_simulation import GrowthEventResponse

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
STAGES = [
    "Germination",
    "Germination",
    "Vegetative",
    "Vegetative",
    "Flowering",
    "Flowering",
    "Fruiting",
    "Fruiting",
    "Grain filling",
    "Grain filling",
    "Harvest",
    "Harvest",
]


class GrowthService:
    def __init__(
        self,
        growth_repo: GrowthRepository,
        field_repo: FieldRepository,
        alert_repo: AlertRepository,
        assessment_repo: AssessmentRepository,
        device_repo: DeviceRepository,
        observation_repo: ObservationRepository,
    ) -> None:
        self.growth_repo = growth_repo
        self.field_repo = field_repo
        self.alert_repo = alert_repo
        self.assessment_repo = assessment_repo
        self.device_repo = device_repo
        self.observation_repo = observation_repo

    async def _build_scenario(
        self,
        *,
        field_id: int,
        crop_profile_id: int,
        scenario_type: str,
        seed: str,
        stressed: bool,
    ) -> GrowthSimulation:
        simulation = GrowthSimulation(
            field_id=field_id,
            crop_profile_id=crop_profile_id,
            scenario_type=scenario_type,
            seed=seed,
            is_illustrative=True,
        )
        await self.growth_repo.add_simulation(simulation)

        year = datetime.now(UTC).year
        for index, (_month, stage) in enumerate(zip(MONTHS, STAGES, strict=True)):
            recovery = 10 if scenario_type == "iot_guided" and stressed and index >= 3 else 0
            degradation = (
                3 * max(0, index - 2) if scenario_type == "normal_control" and stressed else 0
            )
            health = max(25, min(98, 86 - (12 if stressed else 0) + recovery - degradation))
            self.growth_repo.add_event(
                GrowthEvent(
                    simulation_id=simulation.id,
                    event_date=str(date(year, index + 1, 15)),
                    growth_stage=stage,
                    health_index=health,
                    intervention=(
                        "Irrigation alert acted on; moisture recovered." if recovery else None
                    ),
                    risk_marker=(
                        "dry-soil"
                        if stressed and index == 2
                        else "heat-stress"
                        if stressed and index == 3
                        else None
                    ),
                )
            )
        return simulation

    async def start_growth_replay(
        self,
        field: Field,
        scenario: str = "healthy",
    ) -> list[GrowthSimulation]:
        await self.growth_repo.delete_by_field(field.id)

        stressed = scenario != "healthy"
        crop_profile_id = getattr(field, "selected_crop_id", None) or 1
        if isinstance(crop_profile_id, str):
            crop_profile_id = 1

        s1 = await self._build_scenario(
            field_id=field.id,
            crop_profile_id=crop_profile_id,
            scenario_type="iot_guided",
            seed=f"{scenario}-guided-v2",
            stressed=stressed,
        )
        s2 = await self._build_scenario(
            field_id=field.id,
            crop_profile_id=crop_profile_id,
            scenario_type="normal_control",
            seed=f"{scenario}-control-v2",
            stressed=stressed,
        )
        await self.growth_repo.commit()
        return [s1, s2]

    async def ensure_simulations(
        self,
        field_id: int,
        crop_profile_id: int = 1,
    ) -> list[GrowthSimulation]:
        existing = await self.growth_repo.list_by_field(field_id)
        if existing:
            return existing
        field = await self.field_repo.get_by_id(field_id)
        if not field:
            return []
        return await self.start_growth_replay(field, "healthy")

    async def build_simulation_response(self, field_id: int) -> list[dict[str, Any]]:
        simulations = await self.ensure_simulations(field_id, 1)
        result: list[dict[str, Any]] = []
        for sim in simulations:
            events = await self.growth_repo.list_events_for_simulation(sim.id)
            result.append(
                {
                    "id": sim.id,
                    "field_id": sim.field_id,
                    "crop_id": sim.crop_profile_id,
                    "scenario_type": sim.scenario_type,
                    "seed": sim.seed,
                    "is_illustrative": sim.is_illustrative,
                    "events": [
                        GrowthEventResponse(
                            event_date=e.event_date,
                            growth_stage=e.growth_stage,
                            health_index=e.health_index,
                            intervention=e.intervention,
                            risk_marker=e.risk_marker,
                        )
                        for e in events
                    ],
                }
            )
        return result

    async def start_growth_for_field(
        self, field_id: int, scenario: str
    ) -> list[dict[str, Any]]:
        field = await self.field_repo.get_by_id(field_id)
        if not field:
            raise NotFoundError("Field not found")
        await self.start_growth_replay(field, scenario)
        return await self.build_simulation_response(field_id)

    async def reset_demo_data(
        self,
        field: Field,
        scenario: str = "healthy",
    ) -> list[GrowthSimulation]:
        await self.growth_repo.delete_by_field(field.id)
        await self.alert_repo.delete_by_field_with_notifications(field.id)
        await self.assessment_repo.delete_by_field(field.id)
        device_ids = await self.device_repo.list_ids_by_field(field.id)
        await self.observation_repo.delete_by_device_ids(device_ids)
        await self.growth_repo.commit()
        return await self.start_growth_replay(field, scenario)


def _service_from_session(session: AsyncSession) -> GrowthService:
    return GrowthService(
        growth_repo=GrowthRepository(session),
        field_repo=FieldRepository(session),
        alert_repo=AlertRepository(session),
        assessment_repo=AssessmentRepository(session),
        device_repo=DeviceRepository(session),
        observation_repo=ObservationRepository(session),
    )


async def start_growth_replay(
    session: AsyncSession, field: Field, scenario: str = "healthy"
) -> list[GrowthSimulation]:
    return await _service_from_session(session).start_growth_replay(field, scenario)


async def ensure_simulations(
    session: AsyncSession, field_id: int, crop_profile_id: int
) -> list[GrowthSimulation]:
    return await _service_from_session(session).ensure_simulations(field_id, crop_profile_id)


async def reset_demo_data(
    session: AsyncSession, field: Field, scenario: str = "healthy"
) -> list[GrowthSimulation]:
    return await _service_from_session(session).reset_demo_data(field, scenario)
