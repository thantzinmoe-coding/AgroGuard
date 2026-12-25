from fastapi import APIRouter, status

from app.api.dependencies import CurrentUserDep, UserServiceDep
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


@router.post("/auth/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest, service: UserServiceDep) -> AuthTokenResponse:
    return await service.signup(payload)


@router.post("/auth/login", response_model=AuthTokenResponse)
async def login(payload: LoginRequest, service: UserServiceDep) -> AuthTokenResponse:
    return await service.login(payload)


@router.post("/auth/demo-login", response_model=TokenResponse)
async def demo_login(payload: DemoLoginRequest, service: UserServiceDep) -> TokenResponse:
    return await service.demo_login(payload)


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


@router.post("/me/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    user: CurrentUserDep,
    service: UserServiceDep,
) -> MessageResponse:
    return await service.change_password(user, payload)
