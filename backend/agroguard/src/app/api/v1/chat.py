from typing import Annotated

from fastapi import APIRouter, Query, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import ChatServiceDep, OptionalUserIdDep
from app.schemas.chat import (
    CONVERSATION_ID_PATTERN,
    ChatRequest,
    ConversationSummary,
    StoredChatMessage,
)

router = APIRouter(tags=["chat"])

ConversationId = Annotated[str, Query(pattern=CONVERSATION_ID_PATTERN)]


@router.post("/chat", status_code=status.HTTP_200_OK, summary="Send a chat message")
async def chat(
    request: ChatRequest,
    user_id: OptionalUserIdDep,
    service: ChatServiceDep,
) -> StreamingResponse:
    return StreamingResponse(
        service.stream_chat_events(request, user_id=user_id),
        media_type="text/event-stream",
    )


@router.get(
    "/chat/conversations",
    response_model=list[ConversationSummary],
    summary="Past conversations: the ones named in ids, plus all of a signed-in user's",
)
async def chat_conversations(
    user_id: OptionalUserIdDep,
    service: ChatServiceDep,
    ids: Annotated[str, Query(max_length=2000)] = "",
) -> list[ConversationSummary]:
    return await service.list_conversations(ids=ids, user_id=user_id)


@router.get(
    "/chat/history",
    response_model=list[StoredChatMessage],
    summary="Saved messages of one conversation, oldest first",
)
async def chat_history(
    conversation_id: ConversationId,
    service: ChatServiceDep,
) -> list[StoredChatMessage]:
    return await service.get_history(conversation_id)


@router.delete(
    "/chat/history",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete the saved messages of one conversation",
)
async def delete_chat_history(
    conversation_id: ConversationId,
    service: ChatServiceDep,
) -> None:
    await service.delete_history(conversation_id)
