"""Photo quality check and active-learning agronomist review orchestration."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.ml.photo_quality import check_photo_quality
from app.repositories.health_update_repo import HealthUpdateRepository
from app.schemas.photo import (
    LabelledPhoto,
    PhotoQualityResult,
    PhotoReview,
    PhotoReviewRequest,
    ReviewQueueItem,
)
from app.services.health_update_service import (
    ALLOWED_TYPES,
    MAX_FILE_SIZE,
    mongo_guard,
    parse_object_id,
)


def _image_urls(doc: dict[str, Any]) -> tuple[str | None, str | None]:
    base = f"{get_settings().api_v1_prefix}/health-updates/{doc['_id']}"
    return (
        f"{base}/image" if doc.get("image_id") else None,
        f"{base}/mask" if doc.get("mask_id") else None,
    )


def _queue_item(doc: dict[str, Any]) -> ReviewQueueItem:
    image_url, mask_url = _image_urls(doc)
    return ReviewQueueItem(
        id=str(doc["_id"]),
        image_url=image_url,
        mask_url=mask_url,
        plant_type=doc["plant_type"],
        health_status=doc["health_status"],
        disease_name=doc.get("disease_name"),
        detection=doc.get("detection"),
        quality=doc.get("quality"),
        priority=float(doc.get("review_priority", 1.0)),
        reported_at=doc["reported_at"],
    )


class PhotoService:
    def __init__(self, repo: HealthUpdateRepository) -> None:
        self.repo = repo

    async def check_quality(
        self,
        *,
        content_type: str | None,
        data: bytes,
    ) -> PhotoQualityResult:
        if content_type not in ALLOWED_TYPES:
            raise BadRequestError("Upload a JPG, PNG or WEBP image.")
        if len(data) > MAX_FILE_SIZE:
            raise BadRequestError("Image size exceeds the 8 MB limit.")
        return await run_in_threadpool(check_photo_quality, data)

    async def list_review_queue(self, *, limit: int = 20) -> list[ReviewQueueItem]:
        with mongo_guard():
            docs = await self.repo.find_review_queue(limit=limit)
        return [_queue_item(doc) for doc in docs]

    async def review_photo(
        self,
        *,
        update_id: str,
        body: PhotoReviewRequest,
    ) -> PhotoReview:
        plant = (body.plant or "").strip() or None
        condition = (body.condition or "").strip() or None
        if body.usable and not (plant and (body.is_healthy is True or condition)):
            raise ValidationError(
                "A usable photo needs the plant and either 'healthy' or the condition."
            )

        review = {
            "reviewer": body.reviewer.strip(),
            "usable": body.usable,
            "plant": plant if body.usable else None,
            "condition": condition if body.usable else None,
            "is_healthy": body.is_healthy if body.usable else None,
            "note": (body.note or "").strip() or None,
            "reviewed_at": datetime.now(UTC),
        }
        object_id = parse_object_id(update_id, not_found_detail="Photo not found")
        with mongo_guard():
            found = await self.repo.find_by_id(object_id, {"consent_to_train": 1})
            if not found:
                raise NotFoundError("Photo not found")
            if not found.get("consent_to_train"):
                raise ConflictError(
                    "The farmer has not agreed to this photo being reviewed."
                )
            updated = await self.repo.record_review_if_unreviewed(object_id, review)
            if not updated:
                raise ConflictError("This photo has already been reviewed.")
        return PhotoReview(**review)

    async def list_labelled_photos(self, *, limit: int = 500) -> list[LabelledPhoto]:
        with mongo_guard():
            docs = await self.repo.find_labelled(limit=limit)
        items: list[LabelledPhoto] = []
        for doc in docs:
            detection = doc.get("detection") or {}
            items.append(
                LabelledPhoto(
                    id=str(doc["_id"]),
                    image_url=_image_urls(doc)[0],
                    group_id=detection.get("group_id"),
                    model_guess=detection.get("raw_class_name"),
                    model_confidence=detection.get("confidence"),
                    farmer_plant_type=doc["plant_type"],
                    farmer_disease_name=doc.get("disease_name"),
                    review=PhotoReview(**doc["review"]),
                )
            )
        return items
