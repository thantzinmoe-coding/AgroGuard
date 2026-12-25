from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo import ASCENDING

from app.core import mongo

_indexed = False


def reset_index_flag() -> None:
    global _indexed
    _indexed = False


class ChatRepository:
    """MongoDB persistence for AI chat conversations and message history."""

    async def insert_exchange(
        self,
        *,
        conversation_id: str,
        user_id: int | None,
        language: str,
        question: str,
        answer: str,
        created_at: datetime,
    ) -> None:
        global _indexed
        collection = mongo.chat_messages()
        if not _indexed:
            await collection.create_index("conversation_id")
            _indexed = True
        base = {"conversation_id": conversation_id, "user_id": user_id, "language": language}
        await collection.insert_many(
            [
                {**base, "role": "user", "content": question, "created_at": created_at},
                {**base, "role": "assistant", "content": answer, "created_at": created_at},
            ]
        )

    async def list_conversation_summaries(
        self,
        *,
        owners: list[dict[str, Any]],
        limit: int,
    ) -> list[dict[str, Any]]:
        pipeline = [
            {"$match": {"$or": owners}},
            {"$sort": {"created_at": 1, "_id": 1}},
            {
                "$group": {
                    "_id": "$conversation_id",
                    "title": {"$first": "$content"},
                    "last_at": {"$max": "$created_at"},
                    "questions": {"$sum": {"$cond": [{"$eq": ["$role", "user"]}, 1, 0]}},
                }
            },
            {"$sort": {"last_at": -1}},
            {"$limit": limit},
        ]
        cursor = await mongo.chat_messages().aggregate(pipeline)
        return await cursor.to_list(length=limit)

    async def find_history(
        self,
        *,
        conversation_id: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        cursor = (
            mongo.chat_messages()
            .find(
                {"conversation_id": conversation_id},
                {"_id": 0, "role": 1, "content": 1, "created_at": 1},
            )
            .sort([("created_at", ASCENDING), ("_id", ASCENDING)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def delete_history(self, *, conversation_id: str) -> None:
        await mongo.chat_messages().delete_many({"conversation_id": conversation_id})
