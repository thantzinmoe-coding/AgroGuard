from __future__ import annotations

from contextlib import suppress
from typing import Any

from bson import ObjectId
from gridfs.errors import NoFile
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core import mongo


class HealthUpdateRepository:
    """MongoDB + GridFS persistence for health updates, photos, and agronomist reviews."""

    async def list_updates(
        self,
        *,
        diseased_only: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        query = {"is_diseased": True} if diseased_only else {}
        cursor = (
            mongo.health_updates()
            .find(query)
            .sort("reported_at", DESCENDING)
            .skip(skip)
            .limit(limit)
        )
        return [doc async for doc in cursor]

    async def find_by_id(
        self,
        object_id: ObjectId,
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        return await mongo.health_updates().find_one({"_id": object_id}, projection)

    async def insert_update(self, doc: dict[str, Any]) -> ObjectId:
        result = await mongo.health_updates().insert_one(doc)
        return result.inserted_id

    async def update_by_id(
        self,
        object_id: ObjectId,
        changes: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await mongo.health_updates().find_one_and_update(
            {"_id": object_id},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )

    async def delete_by_id(self, object_id: ObjectId) -> dict[str, Any] | None:
        return await mongo.health_updates().find_one_and_delete({"_id": object_id})

    async def upload_image(
        self,
        *,
        filename: str,
        data: bytes,
        metadata: dict[str, Any],
    ) -> Any:
        return await mongo.image_bucket().upload_from_stream(
            filename,
            data,
            metadata=metadata,
        )

    async def read_image(self, file_id: Any) -> tuple[bytes, str] | None:
        try:
            stream = await mongo.image_bucket().open_download_stream(file_id)
        except NoFile:
            return None
        content = await stream.read()
        media_type = (stream.metadata or {}).get("content_type", "application/octet-stream")
        return content, media_type

    async def delete_image_ignore_missing(self, file_id: Any) -> None:
        with suppress(NoFile):
            await mongo.image_bucket().delete(file_id)

    async def count_summary(
        self, *, recent_limit: int = 5
    ) -> tuple[int, int, list[dict[str, Any]]]:
        collection = mongo.health_updates()
        total = await collection.count_documents({})
        diseased = await collection.count_documents({"is_diseased": True})
        recent_cursor = collection.find({}).sort("reported_at", DESCENDING).limit(recent_limit)
        recent = [doc async for doc in recent_cursor]
        return total, diseased, recent

    async def find_review_queue(self, *, limit: int = 20) -> list[dict[str, Any]]:
        waiting = {"consent_to_train": True, "review": None, "image_id": {"$ne": None}}
        cursor = (
            mongo.health_updates()
            .find(waiting)
            .sort([("review_priority", DESCENDING), ("reported_at", ASCENDING)])
            .limit(limit)
        )
        return [doc async for doc in cursor]

    async def record_review_if_unreviewed(
        self,
        object_id: ObjectId,
        review: dict[str, Any],
    ) -> bool:
        result = await mongo.health_updates().update_one(
            {"_id": object_id, "review": None},
            {"$set": {"review": review}},
        )
        return result.matched_count > 0

    async def find_labelled(self, *, limit: int = 500) -> list[dict[str, Any]]:
        ready = {"consent_to_train": True, "review.usable": True, "image_id": {"$ne": None}}
        cursor = mongo.health_updates().find(ready).sort("reported_at", ASCENDING).limit(limit)
        return [doc async for doc in cursor]
