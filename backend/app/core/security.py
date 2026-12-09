"""Password hashing (Argon2id), JWT creation/verification, and auth dependencies."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import User
from app.repositories import auth_repository
from app.utils.exceptions import AuthenticationError

_password_hasher = PasswordHash.recommended()
_bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored Argon2id hash."""
    return _password_hasher.verify(plain_password, hashed_password)


def create_access_token(
    user_id: int,
    email: str,
    expires_delta: timedelta | None = None,
    token_version: int = 1,
) -> tuple[str, str, datetime]:
    """Create a signed HS256 JWT access token with unique jti and expiration."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + delta
    jti = uuid.uuid4().hex

    payload = {
        "sub": str(user_id),
        "email": email,
        "jti": jti,
        "tv": int(token_version),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.effective_auth_secret,
        algorithm=settings.AUTH_ALGORITHM,
    )
    return token, jti, expires_at


def hash_reset_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw password reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_password_reset_token() -> tuple[str, str]:
    """Return (raw_urlsafe_token, sha256_token_hash) for single-use password reset."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_reset_token(raw_token)


def decode_access_token(token: str) -> dict:
    """Decode and verify a JWT access token, raising AuthenticationError if invalid."""
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.effective_auth_secret,
            algorithms=[settings.AUTH_ALGORITHM],
        )
    except ExpiredSignatureError as exc:
        raise AuthenticationError("Authentication token has expired. Please log in again.") from exc
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc


def get_current_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    """Validate Bearer token signature, expiration, and server-side revocation."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication required. Provide a valid Bearer token.")

    payload = decode_access_token(credentials.credentials)
    jti = payload.get("jti")
    sub = payload.get("sub")
    if not jti or not sub:
        raise AuthenticationError("Invalid authentication token payload.")

    if auth_repository.is_token_revoked(db, str(jti)):
        raise AuthenticationError("Session has been logged out. Please log in again.")

    return payload


def get_current_user(
    payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and verify the currently authenticated active User."""
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise AuthenticationError("Invalid authentication token subject.") from exc

    user = auth_repository.get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is unavailable or inactive.")
    token_version = int(payload.get("tv", 1))
    if token_version != int(user.token_version):
        raise AuthenticationError(
            "Session has been invalidated due to a password change. Please log in again."
        )
    return user
