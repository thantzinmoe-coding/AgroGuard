"""Health updates logic: leaf segmentation, photo quality, and MongoDB/GridFS persistence."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import ConnectionFailure

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError
from app.core.mongo import unavailable_detail
from app.ml.leaf_segmentation import segment_leaf
from app.ml.photo_quality import check_photo_quality
from app.repositories.health_update_repo import HealthUpdateRepository
from app.schemas.health_update import (
    ConditionSource,
    HealthUpdateResponse,
    HealthUpdateUpdate,
)

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE = 8 * 1024 * 1024
HEALTHY_STATUSES = {"healthy", "no disease detected"}


@contextmanager
def mongo_guard() -> Iterator[None]:
    try:
        yield
    except ConnectionFailure as exc:
        raise ServiceUnavailableError(unavailable_detail(exc)) from exc


def parse_object_id(
    update_id: str, *, not_found_detail: str = "Health update not found"
) -> ObjectId:
    if not ObjectId.is_valid(update_id):
        raise NotFoundError(not_found_detail)
    return ObjectId(update_id)


def review_priority(confidence: float | None) -> float:
    """How soon an agronomist should look at a photo: the model's doubt, 0 (sure) to 1."""
    if confidence is None:
        return 1.0
    return round(min(1.0, max(0.0, 1.0 - confidence / 100.0)), 3)


def _is_diseased(health_status: str) -> bool:
    return health_status.strip().casefold() not in HEALTHY_STATUSES


def _to_response(doc: dict[str, Any]) -> HealthUpdateResponse:
    update_id = str(doc["_id"])
    base = f"{get_settings().api_v1_prefix}/health-updates/{update_id}"
    return HealthUpdateResponse(
        id=update_id,
        **{k: v for k, v in doc.items() if k not in {"_id", "image_id", "mask_id"}},
        image_url=f"{base}/image" if doc.get("image_id") else None,
        mask_url=f"{base}/mask" if doc.get("mask_id") else None,
    )


class HealthUpdateService:
    def __init__(self, repo: HealthUpdateRepository) -> None:
        self.repo = repo

    async def list_updates(
        self,
        *,
        skip: int = 0,
        limit: int = 50,
        diseased_only: bool = False,
    ) -> list[HealthUpdateResponse]:
        with mongo_guard():
            docs = await self.repo.list_updates(
                diseased_only=diseased_only,
                skip=skip,
                limit=limit,
            )
        return [_to_response(doc) for doc in docs]

    async def create_update(
        self,
        *,
        filename: str | None,
        content_type: str | None,
        image_bytes: bytes,
        plant_type: str,
        health_status: str,
        reported_by: str,
        disease_name: str | None = None,
        is_diseased: bool | None = None,
        township: str | None = None,
        notes: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        consent_to_train: bool = False,
        soil_ph: float | None = None,
        rainfall_mm: float | None = None,
        temperature_c: float | None = None,
        conditions_source: ConditionSource = "manual",
        conditions_captured_at: datetime | None = None,
        detection_group_id: str | None = None,
        detection_raw_class_name: str | None = None,
        detection_confidence: float | None = None,
        detection_severity: str | None = None,
        detection_affected_area: str | None = None,
    ) -> HealthUpdateResponse:
        if content_type not in ALLOWED_TYPES:
            raise BadRequestError("Upload a JPG, PNG or WEBP image.")
        if len(image_bytes) > MAX_FILE_SIZE:
            raise BadRequestError("Image size exceeds the 8 MB limit.")

        try:
            segmentation = await run_in_threadpool(segment_leaf, image_bytes)
        except Exception as exc:
            raise BadRequestError("The image could not be read.") from exc

        quality = await run_in_threadpool(check_photo_quality, image_bytes)
        now = datetime.now(UTC)
        detection = None
        if detection_raw_class_name or detection_confidence is not None:
            detection = {
                "group_id": detection_group_id,
                "raw_class_name": detection_raw_class_name,
                "confidence": detection_confidence,
                "severity": detection_severity,
                "estimated_affected_area": detection_affected_area,
            }

        with mongo_guard():
            image_id = await self.repo.upload_image(
                filename=filename or "photo",
                data=image_bytes,
                metadata={"content_type": content_type, "kind": "original"},
            )
            mask_id = await self.repo.upload_image(
                filename=f"{filename or 'photo'}.mask.png",
                data=segmentation.mask_png,
                metadata={"content_type": "image/png", "kind": "kmeans_mask", "source": image_id},
            )
            doc: dict[str, Any] = {
                "plant_type": plant_type.strip(),
                "health_status": health_status.strip(),
                "disease_name": (disease_name or "").strip() or None,
                "is_diseased": _is_diseased(health_status) if is_diseased is None else is_diseased,
                "township": (township or "").strip() or None,
                "reported_by": reported_by.strip(),
                "notes": (notes or "").strip() or None,
                "latitude": latitude,
                "longitude": longitude,
                "conditions": {
                    "soil_ph": soil_ph,
                    "rainfall_mm": rainfall_mm,
                    "temperature_c": temperature_c,
                    "source": conditions_source,
                    "captured_at": conditions_captured_at,
                },
                "detection": detection,
                "quality": {
                    "ok": quality.ok,
                    "reasons": quality.reasons,
                    "metrics": quality.metrics,
                },
                "consent_to_train": consent_to_train,
                "review": None,
                "review_priority": review_priority(detection_confidence),
                "segmentation": {
                    "affected_percent": segmentation.affected_percent,
                    "leaf_coverage_percent": segmentation.leaf_coverage_percent,
                    "k": segmentation.k,
                    "clusters": [vars(c) for c in segmentation.clusters],
                },
                "image_id": image_id,
                "mask_id": mask_id,
                "reported_at": now,
                "updated_at": None,
            }
            inserted_id = await self.repo.insert_update(doc)
        doc["_id"] = inserted_id
        return _to_response(doc)

    async def get_update(self, update_id: str) -> HealthUpdateResponse:
        object_id = parse_object_id(update_id)
        with mongo_guard():
            doc = await self.repo.find_by_id(object_id)
        if not doc:
            raise NotFoundError("Health update not found")
        return _to_response(doc)

    async def update_details(
        self, update_id: str, data: HealthUpdateUpdate
    ) -> HealthUpdateResponse:
        object_id = parse_object_id(update_id)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("consent_to_train", True) is None:
            changes.pop("consent_to_train")  # a null can't mean "withdrawn"
        if "conditions" in changes and data.conditions is not None:
            changes["conditions"] = data.conditions.model_dump()
        if "health_status" in changes and "is_diseased" not in changes:
            changes["is_diseased"] = _is_diseased(changes["health_status"])
        changes["updated_at"] = datetime.now(UTC)

        with mongo_guard():
            doc = await self.repo.update_by_id(object_id, changes)
        if not doc:
            raise NotFoundError("Health update not found")
        return _to_response(doc)

    async def delete_update(self, update_id: str) -> None:
        object_id = parse_object_id(update_id)
        with mongo_guard():
            doc = await self.repo.delete_by_id(object_id)
            if not doc:
                raise NotFoundError("Health update not found")
            for key in ("image_id", "mask_id"):
                if doc.get(key):
                    await self.repo.delete_image_ignore_missing(doc[key])

    async def read_stored_image(self, update_id: str, key: str) -> tuple[bytes, str]:
        object_id = parse_object_id(update_id)
        with mongo_guard():
            doc = await self.repo.find_by_id(object_id, {key: 1})
            if not doc or not doc.get(key):
                raise NotFoundError("Image not found")
            stored = await self.repo.read_image(doc[key])
            if stored is None:
                raise NotFoundError("Image not found")
            return stored
