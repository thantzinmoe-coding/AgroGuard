"""Fast unit tests for HealthUpdateService and PhotoService with mocked repositories."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, ValidationError
from app.schemas.health_update import HealthUpdateUpdate
from app.schemas.photo import PhotoReviewRequest
from app.services.health_update_service import HealthUpdateService, review_priority
from app.services.photo_service import PhotoService


@pytest.mark.asyncio
async def test_health_update_rejects_bad_mime_and_invalid_id() -> None:
    repo = AsyncMock()
    service = HealthUpdateService(repo)

    with pytest.raises(BadRequestError):
        await service.create_update(
            filename="notes.txt",
            content_type="text/plain",
            image_bytes=b"hello",
            plant_type="Rice",
            health_status="Healthy",
            reported_by="Aung",
        )

    with pytest.raises(NotFoundError):
        await service.get_update("not-an-object-id")


@pytest.mark.asyncio
async def test_health_update_edit_preserves_consent_when_null() -> None:
    oid = ObjectId()
    repo = AsyncMock()
    repo.update_by_id.return_value = {
        "_id": oid,
        "plant_type": "Tomato",
        "health_status": "Healthy",
        "disease_name": None,
        "is_diseased": False,
        "reported_by": "Aung",
        "conditions": {"source": "manual"},
        "consent_to_train": True,
        "reported_at": datetime.now(UTC),
    }
    service = HealthUpdateService(repo)

    res = await service.update_details(
        str(oid),
        HealthUpdateUpdate(health_status="Healthy", consent_to_train=None),
    )
    assert res.is_diseased is False
    sent_changes = repo.update_by_id.call_args[0][1]
    assert "consent_to_train" not in sent_changes


@pytest.mark.asyncio
async def test_photo_review_validation_and_consent_enforcement() -> None:
    oid = ObjectId()
    repo = AsyncMock()
    service = PhotoService(repo)

    with pytest.raises(ValidationError):
        await service.review_photo(
            update_id=str(oid),
            body=PhotoReviewRequest(reviewer="Dr Aye", usable=True),
        )

    repo.find_by_id.return_value = {"_id": oid, "consent_to_train": False}
    with pytest.raises(ConflictError):
        await service.review_photo(
            update_id=str(oid),
            body=PhotoReviewRequest(reviewer="Dr Aye", usable=True, plant="Rice", is_healthy=True),
        )

    repo.find_by_id.return_value = {"_id": oid, "consent_to_train": True}
    repo.record_review_if_unreviewed.return_value = False
    with pytest.raises(ConflictError):
        await service.review_photo(
            update_id=str(oid),
            body=PhotoReviewRequest(reviewer="Dr Aye", usable=True, plant="Rice", is_healthy=True),
        )


def test_review_priority_bounds() -> None:
    assert review_priority(None) == 1.0
    assert review_priority(100.0) == 0.0
    assert review_priority(35.0) == pytest.approx(0.65)
