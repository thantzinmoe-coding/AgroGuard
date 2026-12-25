from fastapi import APIRouter, status

from app.api.dependencies import CurrentTokenDep, CurrentUserDep, UserServiceDep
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

router = APIRouter(tags=["auth"])


@router.post("/auth/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest, service: UserServiceDep) -> AuthTokenResponse:
    return await service.signup(payload)


@router.post("/auth/login", response_model=AuthTokenResponse)
async def login(payload: LoginRequest, service: UserServiceDep) -> AuthTokenResponse:
    return await service.login(payload)


@router.post("/auth/refresh", response_model=AuthTokenResponse)
async def refresh(payload: RefreshTokenRequest, service: UserServiceDep) -> AuthTokenResponse:
    return await service.refresh_session(payload)


@router.post("/auth/logout", response_model=MessageResponse)
async def logout(
    token: CurrentTokenDep,
    service: UserServiceDep,
    payload: LogoutRequest | None = None,
) -> MessageResponse:
    return await service.logout(token, payload)


@router.post("/auth/logout-all", response_model=MessageResponse)
async def logout_all(
    token: CurrentTokenDep,
    service: UserServiceDep,
) -> MessageResponse:
    return await service.logout_all(token)


@router.get("/me", response_model=UserProfileResponse)
async def me(user: CurrentUserDep, service: UserServiceDep) -> UserProfileResponse:
    return await service.get_profile(user)


@router.patch("/me", response_model=UserProfileResponse)
async def update_me(
    payload: UserProfileUpdateRequest,
    user: CurrentUserDep,
    service: UserServiceDep,
) -> UserProfileResponse:
    return await service.update_profile(user, payload)


@router.post("/me/change-password", response_model=ChangePasswordResponse)
async def change_password(
    payload: ChangePasswordRequest,
    user: CurrentUserDep,
    token: CurrentTokenDep,
    service: UserServiceDep,
) -> ChangePasswordResponse:
    return await service.change_password(user, payload, current_token=token)
