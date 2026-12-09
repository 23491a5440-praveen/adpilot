"""Pydantic v2 schemas for user authentication and session responses."""

from datetime import datetime
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_and_validate_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


class UserRegisterRequest(BaseModel):
    """Request payload to register a new AdPilot user account."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_and_validate_email(value)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError(
                "Password must be at least 8 characters and include both letters and numbers."
            )
        return value


class UserLoginRequest(BaseModel):
    """Request payload for user login."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_and_validate_email(value)


class UserResponse(BaseModel):
    """Safe user profile returned by APIs (never includes password hash)."""

    id: int
    full_name: str
    email: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuthTokenResponse(BaseModel):
    """JWT authentication response returned on register and login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class LogoutResponse(BaseModel):
    """Confirmation message returned on logout."""

    message: str


class ForgotPasswordRequest(BaseModel):
    """Request payload to initiate password recovery for an email address."""

    email: str = Field(..., min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_and_validate_email(value)


class ForgotPasswordResponse(BaseModel):
    """Generic password recovery response avoiding account enumeration."""

    message: str
    dev_reset_url: str | None = None


class ResetPasswordRequest(BaseModel):
    """Request payload to confirm a password reset using a single-use token."""

    token: str = Field(..., min_length=16, max_length=512)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("token")
    @classmethod
    def validate_token(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 16:
            raise ValueError("Reset token is invalid or malformed.")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def validate_new_password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError(
                "Password must be at least 8 characters and include both letters and numbers."
            )
        return value


class ResetPasswordResponse(BaseModel):
    """Confirmation message returned after password reset completion."""

    message: str
