from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.observation_repo import ObservationRepository

# Provisional, unvalidated corroboration window. Reuses the same interval
# already used elsewhere in this codebase for device staleness
# (app/services/observation.py's check_stale), rather than inventing an
# unrelated number -- but it has never been tuned or validated specifically
# for corroboration. TO VERIFY.
CORROBORATION_WINDOW = timedelta(minutes=30)

QualityLabel = Literal["unconfirmed", "confirmed", "contradicted"]
OutOfRangeDirection = Literal["below_range", "above_range"]


def evaluate_candidate_values(
    candidate_values: list[float],
    *,
    direction: OutOfRangeDirection,
    range_min: float,
    range_max: float,
) -> QualityLabel:
    if not candidate_values:
        return "unconfirmed"

    has_contradiction = False
    has_same_direction = False
    for value in candidate_values:
        if range_min <= value <= range_max:
            has_contradiction = True
        elif (direction == "below_range" and value < range_min) or (
            direction == "above_range" and value > range_max
        ):
            has_same_direction = True
        else:
            has_contradiction = True

    if has_contradiction:
        return "contradicted"
    if has_same_direction:
        return "confirmed"
    return "unconfirmed"


async def classify_factor_quality_with_repo(
    observation_repo: ObservationRepository,
    *,
    field_id: int,
    factor: str,
    direction: OutOfRangeDirection,
    range_min: float,
    range_max: float,
    recorded_at: datetime,
    exclude_observation_id: int | None,
) -> QualityLabel:
    candidate_values = await observation_repo.list_factor_values_in_window(
        field_id=field_id,
        factor=factor,
        window_start=recorded_at - CORROBORATION_WINDOW,
        window_end=recorded_at + CORROBORATION_WINDOW,
        exclude_observation_id=exclude_observation_id,
    )
    return evaluate_candidate_values(
        candidate_values,
        direction=direction,
        range_min=range_min,
        range_max=range_max,
    )


async def classify_factor_quality(
    session: AsyncSession,
    *,
    field_id: int,
    factor: str,
    direction: OutOfRangeDirection,
    range_min: float,
    range_max: float,
    recorded_at: datetime,
    exclude_observation_id: int | None,
) -> QualityLabel:
    """Label one out-of-range factor reading against nearby readings on the same field."""
    return await classify_factor_quality_with_repo(
        ObservationRepository(session),
        field_id=field_id,
        factor=factor,
        direction=direction,
        range_min=range_min,
        range_max=range_max,
        recorded_at=recorded_at,
        exclude_observation_id=exclude_observation_id,
    )
