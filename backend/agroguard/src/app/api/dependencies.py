"""Shared FastAPI Depends() providers for Redis JWT auth, DB sessions, and domain services."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.exceptions import AppError, UnauthorizedError
from app.core.security import (
    TokenPayload,
    decode_token,
    extract_bearer_token,
    verify_review_token,
)
from app.models.user import User
from app.repositories.chat_repo import ChatRepository
from app.repositories.health_update_repo import HealthUpdateRepository
from app.repositories.region_repo import RegionRepository
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import UserRepository
from app.services.chat_service import ChatService
from app.services.dashboard_service import DashboardService
from app.services.health_update_service import HealthUpdateService
from app.services.photo_service import PhotoService
from app.services.region_service import RegionService
from app.services.user_service import UserService

REVIEW_TOKEN_HEADER = "X-AgroGuard-Review-Token"

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]


def get_token_repository() -> TokenRepository:
    return TokenRepository()


TokenRepoDep = Annotated[TokenRepository, Depends(get_token_repository)]


async def get_current_access_token(
    token_repo: TokenRepoDep,
    authorization: Annotated[str | None, Header()] = None,
) -> TokenPayload:
    raw = extract_bearer_token(authorization)
    if not raw:
        raise UnauthorizedError("Sign in required.")
    payload = decode_token(raw, expected_type="access")
    revoked = await token_repo.is_access_token_revoked(
        user_id=payload.user_id,
        jti=payload.jti,
        token_version=payload.version,
    )
    if revoked:
        raise UnauthorizedError("Token has been revoked.")
    return payload


CurrentTokenDep = Annotated[TokenPayload, Depends(get_current_access_token)]


async def get_current_user(
    session: DbSessionDep,
    token: CurrentTokenDep,
) -> User:
    user = await UserRepository(session).get_by_id(token.user_id)
    if user is None:
        raise UnauthorizedError("Unknown user.")
    return user


async def get_optional_user_id(
    token_repo: TokenRepoDep,
    authorization: Annotated[str | None, Header()] = None,
) -> int | None:
    raw = extract_bearer_token(authorization)
    if not raw:
        return None
    try:
        payload = decode_token(raw, expected_type="access")
        revoked = await token_repo.is_access_token_revoked(
            user_id=payload.user_id,
            jti=payload.jti,
            token_version=payload.version,
        )
        return None if revoked else payload.user_id
    except AppError:
        return None


async def require_reviewer(
    token: Annotated[str | None, Header(alias=REVIEW_TOKEN_HEADER)] = None,
) -> None:
    verify_review_token(token)


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OptionalUserIdDep = Annotated[int | None, Depends(get_optional_user_id)]
ReviewerDep = Annotated[None, Depends(require_reviewer)]


# --- Service providers ---------------------------------------------------


def get_user_service(
    session: DbSessionDep,
    token_repo: TokenRepoDep,
) -> UserService:
    return UserService(UserRepository(session), token_repo)


def get_region_service(session: DbSessionDep) -> RegionService:
    return RegionService(RegionRepository(session))


def get_chat_service() -> ChatService:
    return ChatService(ChatRepository())


def get_health_update_service() -> HealthUpdateService:
    return HealthUpdateService(HealthUpdateRepository())


def get_photo_service() -> PhotoService:
    return PhotoService(HealthUpdateRepository())


def get_dashboard_service() -> DashboardService:
    return DashboardService(HealthUpdateRepository())


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
RegionServiceDep = Annotated[RegionService, Depends(get_region_service)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
HealthUpdateServiceDep = Annotated[HealthUpdateService, Depends(get_health_update_service)]
PhotoServiceDep = Annotated[PhotoService, Depends(get_photo_service)]
DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]
