"""REST API router for user authentication and session management."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_token_payload, get_current_user
from app.models import User
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LogoutResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.schemas.campaign import ErrorResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    responses={
        409: {"model": ErrorResponse, "description": "Email already registered"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
def register(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Register a user, hash password with Argon2id, and return an access token."""
    return auth_service.register_user(db, payload)


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Authenticate user and issue JWT token",
    responses={
        401: {"model": ErrorResponse, "description": "Invalid credentials"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
def login(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Verify credentials and return a signed JWT access token."""
    return auth_service.login_user(db, payload)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Log out and revoke current JWT token",
    responses={401: {"model": ErrorResponse, "description": "Unauthorized"}},
)
def logout(
    token_payload: dict = Depends(get_current_token_payload),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke the current Bearer token server-side."""
    auth_service.logout_token(db, token_payload)
    return LogoutResponse(message="Logged out successfully.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get currently authenticated user",
    responses={401: {"model": ErrorResponse, "description": "Unauthorized"}},
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return safe profile details for the authenticated user."""
    return UserResponse.model_validate(current_user)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request password reset link via email",
    responses={
        422: {"model": ErrorResponse, "description": "Validation error"},
        429: {"model": ErrorResponse, "description": "Too many requests"},
        503: {"model": ErrorResponse, "description": "SMTP service unconfigured or unavailable"},
    },
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    """Initiate email-based password recovery without revealing account existence."""
    client_ip = request.client.host if request.client else "unknown"
    return auth_service.request_password_reset(db, payload, client_ip=client_ip)


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    summary="Reset password with a single-use recovery token",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid, expired, or used reset token"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> ResetPasswordResponse:
    """Validate recovery token, hash new password, and revoke existing sessions."""
    return auth_service.confirm_password_reset(db, payload)
