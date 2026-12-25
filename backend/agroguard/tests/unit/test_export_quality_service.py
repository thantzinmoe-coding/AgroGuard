"""Fast unit tests for ExportQualityService using mocked repositories."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import BadRequestError, NotFoundError, ValidationError
from app.models.export_lot import ExportLot
from app.models.field import Field
from app.schemas.export_quality import (
    ExportLotCreateRequest,
    ExportQualityCriterionCreateRequest,
)
from app.services.export_quality_service import ExportQualityService


def _build_service() -> tuple[ExportQualityService, AsyncMock, AsyncMock]:
    lot_repo = AsyncMock()
    lot_repo.add_lot = MagicMock()
    lot_repo.add_criterion = MagicMock()
    field_repo = AsyncMock()
    obs_repo = AsyncMock()
    assess_repo = AsyncMock()
    service = ExportQualityService(lot_repo, field_repo, obs_repo, assess_repo)
    return service, lot_repo, field_repo


@pytest.mark.asyncio
async def test_create_lot_checks_field_and_fruit_code() -> None:
    service, _lot_repo, field_repo = _build_service()
    field_repo.get_by_id.return_value = None

    with pytest.raises(NotFoundError):
        await service.create_lot(ExportLotCreateRequest(field_id=99, crop_name="Mango"))

    field_repo.get_by_id.return_value = Field(id=1, name="Plot A", latitude=19.0, longitude=96.0)
    with pytest.raises(BadRequestError):
        await service.create_lot(
            ExportLotCreateRequest(field_id=1, crop_name="Mango", fruit_code="not_a_real_fruit")
        )


@pytest.mark.asyncio
async def test_range_criterion_requires_max_threshold() -> None:
    service, lot_repo, _field_repo = _build_service()
    lot_repo.get_by_id.return_value = ExportLot(id=1, field_id=1, crop_name="Rice")

    with pytest.raises(ValidationError):
        await service.create_quality_criterion(
            1,
            ExportQualityCriterionCreateRequest(
                analyte="moisture",
                unit="%",
                operator="range",
                threshold_value=10.0,
                threshold_value_max=None,
                source_name="Buyer spec",
            ),
        )


def test_eu_requirements_rejects_non_eu_member_state() -> None:
    fruits = ExportQualityService.list_fruits()
    assert fruits
    with pytest.raises(ValidationError):
        ExportQualityService.get_eu_requirements(fruit=fruits[0].fruit_code, member_state="GB")
