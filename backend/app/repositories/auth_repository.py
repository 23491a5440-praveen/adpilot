"""SQLAlchemy 2.0 repository queries for User, RevokedToken, and PasswordResetToken."""

from datetime import datetime, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import PasswordResetToken, RevokedToken, User


def get_user_by_id(db: Session, user_id: int) -> User | None:
    """Return User by ID or None."""
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Return User by normalized lowercase email or None."""
    stmt = select(User).where(User.email == email.strip().lower())
    return db.scalar(stmt)


def create_user(db: Session, user: User) -> User:
    """Persist a new User and return refreshed instance."""
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def is_token_revoked(db: Session, jti: str) -> bool:
    """Return True when a token's jti has been revoked via logout."""
    stmt = select(RevokedToken.id).where(RevokedToken.jti == jti)
    return db.scalar(stmt) is not None


def revoke_token(db: Session, *, jti: str, expires_at: datetime) -> None:
    """Store a revoked JWT ID and prune already-expired revocation rows."""
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now_naive))
    if not is_token_revoked(db, jti):
        db.add(RevokedToken(jti=jti, expires_at=expires_at))
    db.commit()


def create_password_reset_token(
    db: Session,
    *,
    user_id: int,
    token_hash: str,
    expires_at: datetime,
) -> PasswordResetToken:
    """Invalidate prior unused reset tokens for user_id and persist a new hashed token."""
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now_naive)
    )
    record = PasswordResetToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_password_reset_token_by_hash(
    db: Session,
    token_hash: str,
) -> PasswordResetToken | None:
    """Look up a PasswordResetToken record by its SHA-256 hex digest."""
    stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    return db.scalar(stmt)


def complete_password_reset(
    db: Session,
    *,
    user: User,
    reset_token: PasswordResetToken,
    new_hashed_password: str,
) -> None:
    """Atomically update password, invalidate active JWTs, and consume reset tokens."""
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    reset_token.used_at = now_naive
    db.add(reset_token)

    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now_naive)
    )

    user.hashed_password = new_hashed_password
    user.token_version = int(user.token_version or 1) + 1
    db.add(user)
    db.commit()
