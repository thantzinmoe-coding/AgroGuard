from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.growth_simulation import GrowthSimulation
from app.models.growth_simulation_event import GrowthEvent


class GrowthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_field(self, field_id: int) -> list[GrowthSimulation]:
        result = await self.session.execute(
            select(GrowthSimulation).where(GrowthSimulation.field_id == field_id)
        )
        return list(result.scalars().all())

    async def list_events_for_simulation(self, simulation_id: int) -> list[GrowthEvent]:
        result = await self.session.execute(
            select(GrowthEvent)
            .where(GrowthEvent.simulation_id == simulation_id)
            .order_by(GrowthEvent.event_date)
        )
        return list(result.scalars().all())

    async def add_simulation(self, simulation: GrowthSimulation) -> GrowthSimulation:
        self.session.add(simulation)
        await self.session.flush()
        return simulation

    def add_event(self, event: GrowthEvent) -> GrowthEvent:
        self.session.add(event)
        return event

    async def delete_by_field(self, field_id: int) -> None:
        sims = await self.list_by_field(field_id)
        for sim in sims:
            await self.session.execute(
                delete(GrowthEvent).where(GrowthEvent.simulation_id == sim.id)
            )
        await self.session.execute(
            delete(GrowthSimulation).where(GrowthSimulation.field_id == field_id)
        )

    async def commit(self) -> None:
        await self.session.commit()
