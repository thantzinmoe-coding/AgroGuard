from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    current_user,
    dummy_verify_password,
    hash_password,
    sign_token,
    verify_password,
)
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.db.session import get_db_session
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    SignupRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from app.schemas.billing import DemoLoginRequest, TokenResponse

router = APIRouter(tags=["auth"])

DEMO_USERS = {
    "free@demo.com": ("Free Demo", "free"),
    "pro@demo.com": ("Pro Demo", "pro"),
}


def _auth_token_response(user: User) -> AuthTokenResponse:
    return AuthTokenResponse(
        access_token=sign_token(user.id, user.display_name),
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        user=UserProfileResponse.model_validate(user),
    )


@router.post("/auth/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> AuthTokenResponse:
    email = str(payload.email).lower()
    existing = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in instead.",
        )

    now = datetime.now(UTC)
    user = User(
        email=email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        is_verified=False,
        last_login_at=now,
    )
    session.add(user)
    try:
        await session.flush()
        await session.execute(
            insert(Subscription)
            .values(user_id=user.id, plan="free", status="active", current_period_end=None)
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in instead.",
        ) from exc

    await session.refresh(user)
    return _auth_token_response(user)


@router.post("/auth/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> AuthTokenResponse:
    email = str(payload.email).lower()
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None or not user.password_hash:
        dummy_verify_password(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.last_login_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return _auth_token_response(user)


@router.post("/auth/demo-login", response_model=TokenResponse)
async def demo_login(
    payload: DemoLoginRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> TokenResponse:
    if get_settings().environment == "production":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    email = payload.email.strip().lower()
    if email not in DEMO_USERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use free@demo.com or pro@demo.com.",
        )
    display_name, plan = DEMO_USERS[email]
    await session.execute(
        insert(User)
        .values(email=email, display_name=display_name)
        .on_conflict_do_nothing(index_elements=["email"])
    )
    user = (await session.execute(select(User).where(User.email == email))).scalar_one()
    period_end = datetime.now(UTC) + timedelta(days=365) if plan == "pro" else None
    await session.execute(
        insert(Subscription)
        .values(user_id=user.id, plan=plan, status="active", current_period_end=period_end)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    await session.commit()
    return TokenResponse(
        access_token=sign_token(user.id, user.display_name),
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
    )


@router.get("/me", response_model=UserProfileResponse)
async def me(user: Annotated[User, Depends(current_user)]) -> UserProfileResponse:
    return UserProfileResponse.model_validate(user)


@router.patch("/me", response_model=UserProfileResponse)
async def update_me(
    payload: UserProfileUpdateRequest,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> UserProfileResponse:
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "display_name" and not value:
            continue
        setattr(user, field, value)
    user.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return UserProfileResponse.model_validate(user)


@router.post("/me/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)] = None,
) -> MessageResponse:
    if not user.password_hash or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )
    user.password_hash = hash_password(payload.new_password)
    user.updated_at = datetime.now(UTC)
    await session.commit()
    return MessageResponse(message="Password changed successfully.")
