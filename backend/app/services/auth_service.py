"""Authentication service for registration, login, logout, and password recovery."""

from collections import deque
from datetime import datetime, timedelta, timezone
import logging
from threading import Lock

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_password_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.models import User
from app.repositories import auth_repository
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services import email_service
from app.utils.exceptions import (
    AuthenticationError,
    BadRequestError,
    ConflictError,
    RateLimitError,
    ServiceUnavailableError,
)

logger = logging.getLogger(__name__)

_RATE_LOCK = Lock()
_RESET_RATE_BUCKETS: dict[str, deque[datetime]] = {}

GENERIC_RESET_MESSAGE = (
    "If an account with that email address exists, a password reset link has been sent."
)


def reset_password_rate_limiter() -> None:
    """Clear in-memory password reset rate limit buckets (intended for tests)."""
    with _RATE_LOCK:
        _RESET_RATE_BUCKETS.clear()


def _enforce_reset_rate_limit(key: str) -> None:
    """Apply sliding-window rate limiting to password recovery requests."""
    settings = get_settings()
    limit = max(1, int(settings.PASSWORD_RESET_RATE_LIMIT_MAX))
    window_s = max(1, int(settings.PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS))
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=window_s)

    with _RATE_LOCK:
        bucket = _RESET_RATE_BUCKETS.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitError(
                "Too many password reset requests. Please wait before trying again."
            )
        bucket.append(now)


def _issue_token_response(user: User) -> AuthTokenResponse:
    settings = get_settings()
    token, _jti, _exp = create_access_token(
        user.id,
        user.email,
        token_version=int(user.token_version or 1),
    )
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


def register_user(db: Session, payload: UserRegisterRequest) -> AuthTokenResponse:
    """Register a new user with hashed password and issue an access token."""
    existing = auth_repository.get_user_by_email(db, payload.email)
    if existing is not None:
        raise ConflictError("An account with this email address already exists.")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        is_active=True,
        token_version=1,
    )
    created = auth_repository.create_user(db, user)
    return _issue_token_response(created)


def login_user(db: Session, payload: UserLoginRequest) -> AuthTokenResponse:
    """Verify email & password and issue a signed JWT access token."""
    user = auth_repository.get_user_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthenticationError("Invalid email or password.")

    if not user.is_active:
        raise AuthenticationError("User account is inactive.")

    return _issue_token_response(user)


def logout_token(db: Session, token_payload: dict) -> None:
    """Revoke the current JWT token ID so it cannot be reused."""
    jti = str(token_payload["jti"])
    exp_ts = token_payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(int(exp_ts), tz=timezone.utc).replace(tzinfo=None)
        if exp_ts
        else datetime.now(timezone.utc).replace(tzinfo=None)
    )
    auth_repository.revoke_token(db, jti=jti, expires_at=expires_at)


def request_password_reset(
    db: Session,
    payload: ForgotPasswordRequest,
    *,
    client_ip: str = "unknown",
) -> ForgotPasswordResponse:
    """Initiate email password recovery with rate limiting and zero account enumeration."""
    settings = get_settings()
    _enforce_reset_rate_limit(f"ip:{client_ip}")
    _enforce_reset_rate_limit(f"email:{payload.email}")

    # Check email transport availability BEFORE querying user records so missing
    # SMTP configuration never leaks account existence and never pretends an email was sent.
    if not settings.is_smtp_configured and not settings.allow_dev_reset_link:
        logger.error(
            "Password recovery cannot proceed: SMTP_HOST and SMTP_FROM_EMAIL are not configured."
        )
        raise ServiceUnavailableError(
            "Password recovery email service is not configured. "
            "Administrator must configure SMTP_HOST and SMTP_FROM_EMAIL in .env."
        )

    user = auth_repository.get_user_by_email(db, payload.email)
    dev_url: str | None = None

    if user is not None and user.is_active:
        raw_token, token_hash = generate_password_reset_token()
        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=int(settings.PASSWORD_RESET_EXPIRE_MINUTES))
        ).replace(tzinfo=None)

        auth_repository.create_password_reset_token(
            db,
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        reset_link = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/reset-password?token={raw_token}"

        if settings.is_smtp_configured:
            email_service.send_password_reset_email(
                recipient_email=user.email,
                recipient_name=user.full_name,
                reset_url=reset_link,
                expires_minutes=int(settings.PASSWORD_RESET_EXPIRE_MINUTES),
            )
        elif settings.allow_dev_reset_link:
            # Isolated development-only helper; disabled unconditionally in production.
            logger.info("Generated development-only password reset link for user_id=%s", user.id)
            dev_url = reset_link

    return ForgotPasswordResponse(
        message=GENERIC_RESET_MESSAGE,
        dev_reset_url=dev_url if settings.allow_dev_reset_link else None,
    )


def confirm_password_reset(
    db: Session,
    payload: ResetPasswordRequest,
) -> ResetPasswordResponse:
    """Validate single-use reset token, update Argon2id password, and revoke active sessions."""
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    token_hash = hash_reset_token(payload.token)
    record = auth_repository.get_password_reset_token_by_hash(db, token_hash)

    if record is None or record.used_at is not None or record.expires_at <= now_naive:
        raise BadRequestError("This password reset link is invalid, expired, or has already been used.")

    user = auth_repository.get_user_by_id(db, record.user_id)
    if user is None or not user.is_active:
        raise BadRequestError("This password reset link is invalid, expired, or has already been used.")

    new_hash = hash_password(payload.new_password)
    auth_repository.complete_password_reset(
        db,
        user=user,
        reset_token=record,
        new_hashed_password=new_hash,
    )
    return ResetPasswordResponse(
        message="Your password has been reset successfully. Please sign in with your new password."
    )
