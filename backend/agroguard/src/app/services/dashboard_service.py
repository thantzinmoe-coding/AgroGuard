from __future__ import annotations

from pymongo.errors import PyMongoError

from app.core.exceptions import ServiceUnavailableError
from app.repositories.health_update_repo import HealthUpdateRepository
from app.schemas.dashboard import DashboardResponse, FarmRecords, RecentUpdate
from app.services import dashboard_data


class DashboardService:
    def __init__(self, health_update_repo: HealthUpdateRepository) -> None:
        self.health_update_repo = health_update_repo

    async def _farm_records(self) -> FarmRecords:
        try:
            total, diseased, recent_docs = await self.health_update_repo.count_summary(
                recent_limit=5
            )
            recent = [
                RecentUpdate(
                    plant_type=doc["plant_type"],
                    health_status=doc["health_status"],
                    disease_name=doc.get("disease_name"),
                    township=doc.get("township"),
                    reported_at=doc.get("reported_at"),
                )
                for doc in recent_docs
            ]
        except PyMongoError:
            return FarmRecords(available=False)
        return FarmRecords(available=True, total=total, diseased=diseased, recent=recent)

    async def get_stats(self, *, crop: str) -> DashboardResponse:
        try:
            crops = dashboard_data.price_crops()
            return DashboardResponse(
                records=await self._farm_records(),
                prices=dashboard_data.asean_prices(crop if crop in crops else crops[0]),
                price_crops=crops,
                price_crop_names_mm=dashboard_data.crop_names_mm(),
                myanmar=dashboard_data.myanmar_crops(),
            )
        except dashboard_data.DashboardDataError as exc:
            raise ServiceUnavailableError(str(exc)) from exc
