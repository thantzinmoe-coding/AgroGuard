from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    UnauthorizedError,
)
from app.core.security import (
    TokenPayload,
    decode_token,
    dummy_verify_password,
    hash_password,
    sign_access_token,
    sign_refresh_token,
    verify_password,
)
from app.models.user import User
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    SignupRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)


class UserService:
    def __init__(self, user_repo: UserRepository, token_repo: TokenRepository) -> None:
        self.user_repo = user_repo
        self.token_repo = token_repo

    async def _issue_token_pair(
        self,
        user: User,
        *,
        version: int | None = None,
    ) -> tuple[str, str, int]:
        token_version = (
            version
            if version is not None
            else await self.token_repo.get_user_token_version(user.id)
        )
        access_token, access_payload = sign_access_token(
            user.id,
            user.display_name,
            version=token_version,
        )
        refresh_token, refresh_payload = sign_refresh_token(
            user.id,
            user.display_name,
            version=token_version,
        )
        await self.token_repo.store_refresh_token(
            user_id=user.id,
            jti=refresh_payload.jti,
            ttl_seconds=refresh_payload.remaining_ttl_seconds,
        )
        return access_token, refresh_token, access_payload.remaining_ttl_seconds

    async def _auth_token_response(
        self,
        user: User,
        *,
        version: int | None = None,
    ) -> AuthTokenResponse:
        access_token, refresh_token, expires_in = await self._issue_token_pair(
            user,
            version=version,
        )
        return AuthTokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            user=UserProfileResponse.model_validate(user),
        )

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
            await self.user_repo.commit()
        except IntegrityError as exc:
            await self.user_repo.rollback()
            raise ConflictError(
                "An account with this email already exists. Please sign in instead."
            ) from exc

        await self.user_repo.refresh(user)
        return await self._auth_token_response(user)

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
        return await self._auth_token_response(user)

    async def refresh_session(self, payload: RefreshTokenRequest) -> AuthTokenResponse:
        token_data = decode_token(payload.refresh_token, expected_type="refresh")
        current_version = await self.token_repo.get_user_token_version(token_data.user_id)
        if current_version > token_data.version:
            raise UnauthorizedError("Refresh token has been revoked.")

        consumed = await self.token_repo.consume_refresh_token(
            user_id=token_data.user_id,
            jti=token_data.jti,
        )
        if not consumed:
            raise UnauthorizedError("Refresh token is invalid or has already been used.")

        user = await self.user_repo.get_by_id(token_data.user_id)
        if user is None:
            raise UnauthorizedError("Unknown user.")
        return await self._auth_token_response(user, version=current_version)

    async def logout(
        self,
        access_token: TokenPayload,
        payload: LogoutRequest | None = None,
    ) -> MessageResponse:
        await self.token_repo.blacklist_access_token(
            jti=access_token.jti,
            remaining_ttl_seconds=access_token.remaining_ttl_seconds,
        )
        if payload and payload.refresh_token:
            try:
                refresh_data = decode_token(payload.refresh_token, expected_type="refresh")
            except UnauthorizedError:
                refresh_data = None
            if refresh_data and refresh_data.user_id == access_token.user_id:
                await self.token_repo.revoke_refresh_token(
                    user_id=refresh_data.user_id,
                    jti=refresh_data.jti,
                )
        return MessageResponse(message="Signed out successfully.")

    async def logout_all(self, access_token: TokenPayload) -> MessageResponse:
        await self.token_repo.revoke_all_user_tokens(
            user_id=access_token.user_id,
            current_jti=access_token.jti,
            current_remaining_ttl=access_token.remaining_ttl_seconds,
        )
        return MessageResponse(message="Signed out from all sessions.")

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
        *,
        current_token: TokenPayload | None = None,
    ) -> ChangePasswordResponse:
        if not user.password_hash or not verify_password(
            payload.current_password, user.password_hash
        ):
            raise BadRequestError("Current password is incorrect.")
        if payload.current_password == payload.new_password:
            raise BadRequestError("New password must be different from your current password.")
        user.password_hash = hash_password(payload.new_password)
        user.updated_at = datetime.now(UTC)
        await self.user_repo.commit()

        new_version = await self.token_repo.revoke_all_user_tokens(
            user_id=user.id,
            current_jti=current_token.jti if current_token else None,
            current_remaining_ttl=current_token.remaining_ttl_seconds if current_token else 0,
        )
        access_token, refresh_token, expires_in = await self._issue_token_pair(
            user,
            version=new_version,
        )
        return ChangePasswordResponse(
            message="Password changed successfully.",
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
        )
