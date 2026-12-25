from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

UserRole = Literal["farmer", "agronomist", "researcher", "other"]


def _clean_optional_str(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


class SignupRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("display_name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    is_verified: bool
    phone: str | None = None
    region: str | None = None
    township: str | None = None
    farm_name: str | None = None
    farm_size_acres: float | None = None
    primary_crops: str | None = None
    role: str = "farmer"
    bio: str | None = None
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None = None


class UserProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    region: str | None = Field(default=None, max_length=100)
    township: str | None = Field(default=None, max_length=100)
    farm_name: str | None = Field(default=None, max_length=120)
    farm_size_acres: float | None = Field(default=None, ge=0, le=1_000_000)
    primary_crops: str | None = Field(default=None, max_length=255)
    role: UserRole | None = None
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("display_name", mode="before")
    @classmethod
    def _strip_display_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator(
        "phone", "region", "township", "farm_name", "primary_crops", "bio", mode="before"
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        return _clean_optional_str(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: int
    email: str
    display_name: str
    user: UserProfileResponse


class MessageResponse(BaseModel):
    message: str


class ChangePasswordResponse(MessageResponse):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
