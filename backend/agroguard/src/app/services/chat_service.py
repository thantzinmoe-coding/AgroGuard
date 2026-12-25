from __future__ import annotations

import json
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ServiceUnavailableError
from app.core.mongo import unavailable_detail
from app.repositories.chat_repo import ChatRepository
from app.schemas.chat import (
    CONVERSATION_ID_PATTERN,
    ChatRequest,
    ConversationSummary,
    StoredChatMessage,
)
from app.services import llm

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 200
CONVERSATION_LIMIT = 50
TITLE_LENGTH = 60


class ChatService:
    def __init__(self, chat_repo: ChatRepository) -> None:
        self.chat_repo = chat_repo

    async def _save_exchange(
        self,
        *,
        conversation_id: str,
        user_id: int | None,
        language: str,
        question: str,
        answer: str,
    ) -> None:
        try:
            await self.chat_repo.insert_exchange(
                conversation_id=conversation_id,
                user_id=user_id,
                language=language,
                question=question,
                answer=answer,
                created_at=datetime.now(UTC),
            )
        except Exception:
            logger.warning("chat history was not saved", exc_info=True)

    async def stream_chat_events(
        self,
        request: ChatRequest,
        *,
        user_id: int | None,
    ) -> AsyncIterator[str]:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        question = (
            messages[-1]["content"] if messages and messages[-1]["role"] == "user" else None
        )

        answer: list[str] = []
        used: list[str] = []
        async for chunk in llm.stream_chat(messages, request.language, used.append):
            answer.append(chunk)
            yield f"data: {json.dumps({'content': chunk, 'done': False})}\n\n"
        if request.conversation_id and question is not None:
            await self._save_exchange(
                conversation_id=request.conversation_id,
                user_id=user_id,
                language=request.language,
                question=question,
                answer="".join(answer),
            )
        done = {"content": "", "done": True, "provider": used[0] if used else None}
        yield f"data: {json.dumps(done)}\n\n"

    async def list_conversations(
        self,
        *,
        ids: str,
        user_id: int | None,
    ) -> list[ConversationSummary]:
        wanted = [i for i in ids.split(",") if re.fullmatch(CONVERSATION_ID_PATTERN, i)]
        owners: list[dict[str, Any]] = [
            {"conversation_id": {"$in": wanted[:CONVERSATION_LIMIT]}}
        ]
        if user_id is not None:
            owners.append({"user_id": user_id})

        try:
            rows = await self.chat_repo.list_conversation_summaries(
                owners=owners,
                limit=CONVERSATION_LIMIT,
            )
        except Exception as exc:
            logger.warning("chat conversations could not be read", exc_info=True)
            raise ServiceUnavailableError(unavailable_detail(exc)) from exc

        return [
            ConversationSummary(
                conversation_id=row["_id"],
                title=row["title"][:TITLE_LENGTH],
                last_at=row["last_at"],
                questions=row["questions"],
            )
            for row in rows
        ]

    async def get_history(self, conversation_id: str) -> list[StoredChatMessage]:
        try:
            rows = await self.chat_repo.find_history(
                conversation_id=conversation_id,
                limit=HISTORY_LIMIT,
            )
        except Exception as exc:
            logger.warning("chat history could not be read", exc_info=True)
            raise ServiceUnavailableError(unavailable_detail(exc)) from exc
        return [StoredChatMessage(**row) for row in rows]

    async def delete_history(self, conversation_id: str) -> None:
        try:
            await self.chat_repo.delete_history(conversation_id=conversation_id)
        except Exception as exc:
            raise ServiceUnavailableError(unavailable_detail(exc)) from exc
