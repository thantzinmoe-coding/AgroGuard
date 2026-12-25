from __future__ import annotations

from uuid import uuid4

from app.core.exceptions import NotFoundError
from app.repositories.field_repo import FieldRepository
from app.schemas.demo import DemoResetRequest
from app.schemas.sensor_observation import IngestObservationRequest
from app.services.growth_sim import GrowthService
from app.services.observation import ObservationService

VALID_SCENARIOS = {"healthy", "dry-soil", "heat-stress"}


class DemoService:
    def __init__(
        self,
        field_repo: FieldRepository,
        growth_service: GrowthService,
        observation_service: ObservationService,
    ) -> None:
        self.field_repo = field_repo
        self.growth_service = growth_service
        self.observation_service = observation_service

    @staticmethod
    def list_scenarios() -> list[dict[str, str]]:
        return [
            {"id": "healthy", "label": "Healthy baseline"},
            {"id": "dry-soil", "label": "Dry soil critical"},
            {"id": "heat-stress", "label": "Heat stress warning"},
        ]

    async def reset_scenario(self, scenario_id: str) -> dict[str, str]:
        if scenario_id not in VALID_SCENARIOS:
            raise NotFoundError("Demo scenario not found")
        return await self.reset_demo(DemoResetRequest(scenario=scenario_id))

    async def reset_demo(self, data: DemoResetRequest) -> dict[str, str]:
        field = await self.field_repo.get_by_id(1)
        if not field:
            raise NotFoundError("Demo field not found")

        await self.growth_service.reset_demo_data(field, data.scenario)

        if data.scenario == "dry-soil":
            await self.observation_service.ingest_observation(
                IngestObservationRequest(
                    event_id=f"demo-reset-dry-{uuid4().hex}",
                    device_id=1,
                    soil_moisture=12,
                    temperature=30,
                    humidity=68,
                    ph=6.4,
                    light=60,
                )
            )
        elif data.scenario == "heat-stress":
            await self.observation_service.ingest_observation(
                IngestObservationRequest(
                    event_id=f"demo-reset-heat-{uuid4().hex}",
                    device_id=1,
                    soil_moisture=62,
                    temperature=42,
                    humidity=55,
                    ph=6.4,
                    light=75,
                )
            )

        return {
            "scenarioId": data.scenario,
            "message": "Demo data cleared and re-seeded",
        }
