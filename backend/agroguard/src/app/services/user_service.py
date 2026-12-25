from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    dummy_verify_password,
    hash_password,
    sign_token,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repo import UserRepository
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

DEMO_USERS: dict[str, tuple[str, str]] = {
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


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    async def signup(self, payload: SignupRequest) -> AuthTokenResponse:
        email = str(payload.email).lower()
        existing = await self.user_repo.get_by_email(email)
        if existing is not None:
            raise ConflictError(
                "An account with this email already exists. Please sign in instead."
            )

        now = datetime.now(UTC)
        user = User(
            email=email,
            display_name=payload.display_name,
            password_hash=hash_password(payload.password),
            is_verified=False,
            last_login_at=now,
        )
        try:
            await self.user_repo.add(user)
            await self.user_repo.ensure_subscription(
                user_id=user.id,
                plan="free",
                status="active",
                current_period_end=None,
            )
            await self.user_repo.commit()
        except IntegrityError as exc:
            await self.user_repo.rollback()
            raise ConflictError(
                "An account with this email already exists. Please sign in instead."
            ) from exc

        await self.user_repo.refresh(user)
        return _auth_token_response(user)

    async def login(self, payload: LoginRequest) -> AuthTokenResponse:
        email = str(payload.email).lower()
        user = await self.user_repo.get_by_email(email)
        if user is None or not user.password_hash:
            dummy_verify_password(payload.password)
            raise UnauthorizedError("Invalid email or password.")
        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")

        user.last_login_at = datetime.now(UTC)
        await self.user_repo.commit()
        await self.user_repo.refresh(user)
        return _auth_token_response(user)

    async def demo_login(self, payload: DemoLoginRequest) -> TokenResponse:
        if get_settings().environment == "production":
            raise NotFoundError("Not found.")
        email = payload.email.strip().lower()
        if email not in DEMO_USERS:
            raise BadRequestError("Use free@demo.com or pro@demo.com.")

        display_name, plan = DEMO_USERS[email]
        await self.user_repo.insert_ignore_conflict(email=email, display_name=display_name)
        user = await self.user_repo.get_by_email(email)
        if user is None:
            raise NotFoundError("Demo user could not be loaded.")

        period_end = datetime.now(UTC) + timedelta(days=365) if plan == "pro" else None
        await self.user_repo.ensure_subscription(
            user_id=user.id,
            plan=plan,
            status="active",
            current_period_end=period_end,
        )
        await self.user_repo.commit()
        return TokenResponse(
            access_token=sign_token(user.id, user.display_name),
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
        )

    async def get_profile(self, user: User) -> UserProfileResponse:
        return UserProfileResponse.model_validate(user)

    async def update_profile(
        self,
        user: User,
        payload: UserProfileUpdateRequest,
    ) -> UserProfileResponse:
        updates = payload.model_dump(exclude_unset=True)
        for field_name, value in updates.items():
            if field_name == "display_name" and not value:
                continue
            setattr(user, field_name, value)
        user.updated_at = datetime.now(UTC)
        await self.user_repo.commit()
        await self.user_repo.refresh(user)
        return UserProfileResponse.model_validate(user)

    async def change_password(
        self,
        user: User,
        payload: ChangePasswordRequest,
    ) -> MessageResponse:
        if not user.password_hash or not verify_password(
            payload.current_password, user.password_hash
        ):
            raise BadRequestError("Current password is incorrect.")
        if payload.current_password == payload.new_password:
            raise BadRequestError("New password must be different from your current password.")
        user.password_hash = hash_password(payload.new_password)
        user.updated_at = datetime.now(UTC)
        await self.user_repo.commit()
        return MessageResponse(message="Password changed successfully.")
