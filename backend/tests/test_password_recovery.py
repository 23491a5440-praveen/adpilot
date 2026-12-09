"""Pytest suite for Password Recovery, Token Hashing, Session Revocation, and SMTP Config."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
import smtplib

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models import PasswordResetToken, User
from app.services import auth_service


def _extract_token_from_email_body(body_text: str) -> str:
    match = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", body_text)
    assert match is not None, f"Reset URL token not found in email body: {body_text}"
    return match.group(1)


@pytest.fixture()
def recovery_env(tmp_path, monkeypatch):
    """Provide an isolated SQLite DB, cleared rate limiter, and TestClient."""
    monkeypatch.setenv("ADPILOT_SETTINGS_FILE", str(tmp_path / "recovery_settings.json"))
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-recovery-secret-key-at-least-32-chars")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.local")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "noreply@adpilot.local")
    monkeypatch.setenv("SMTP_USE_TLS", "false")
    monkeypatch.setenv("SMTP_USE_SSL", "false")
    monkeypatch.setenv("DEV_RETURN_RESET_LINK", "false")
    get_settings.cache_clear()
    auth_service.reset_password_rate_limiter()

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    sent_emails: list[dict] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=10, **_kwargs):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def starttls(self, **_kwargs):
            return None

        def login(self, _user, _pw):
            return None

        def send_message(self, msg):
            sent_emails.append(
                {
                    "to": msg["To"],
                    "from": msg["From"],
                    "subject": msg["Subject"],
                    "body": msg.get_content(),
                }
            )

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    yield {
        "client": client,
        "session_local": session_local,
        "sent_emails": sent_emails,
        "monkeypatch": monkeypatch,
    }

    app.dependency_overrides.clear()
    auth_service.reset_password_rate_limiter()
    get_settings.cache_clear()
    engine.dispose()


def _register_user(client: TestClient, email: str, password: str = "OldPass123") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Recovery User", "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_forgot_password_generic_response_for_existing_and_unknown_email(recovery_env):
    client = recovery_env["client"]
    sent = recovery_env["sent_emails"]
    _register_user(client, "alice@adpilot.local")

    res_known = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "Alice@adpilot.local"},
    )
    res_unknown = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@adpilot.local"},
    )

    assert res_known.status_code == 200
    assert res_unknown.status_code == 200
    assert res_known.json() == res_unknown.json()
    assert res_known.json()["dev_reset_url"] is None
    assert len(sent) == 1
    assert sent[0]["to"] == "alice@adpilot.local"


def test_reset_tokens_stored_hashed_and_single_use_full_flow(recovery_env):
    client = recovery_env["client"]
    sent = recovery_env["sent_emails"]
    session_local = recovery_env["session_local"]

    reg = _register_user(client, "bob@adpilot.local", password="InitialPass1")
    session1_token = reg["access_token"]
    login2 = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@adpilot.local", "password": "InitialPass1"},
    )
    assert login2.status_code == 200
    session2_token = login2.json()["access_token"]

    req_res = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "bob@adpilot.local"},
    )
    assert req_res.status_code == 200
    assert len(sent) == 1
    raw_token = _extract_token_from_email_body(sent[0]["body"])
    expected_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    # Verify DB stores only SHA-256 hash, never raw token
    with session_local() as db:
        stored = db.scalar(select(PasswordResetToken))
        assert stored is not None
        assert stored.token_hash == expected_hash
        assert stored.token_hash != raw_token
        assert stored.used_at is None

    # Confirm password reset
    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "UpdatedPass99"},
    )
    assert reset_res.status_code == 200

    # Reused token must be rejected
    reuse_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPass99"},
    )
    assert reuse_res.status_code == 400

    # Existing sessions (Session 1 & Session 2) must be revoked immediately
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {session1_token}"}).status_code == 401
    assert client.get("/api/v1/campaigns", headers={"Authorization": f"Bearer {session2_token}"}).status_code == 401

    # Old password no longer works
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@adpilot.local", "password": "InitialPass1"},
    )
    assert old_login.status_code == 401

    # New password works and issues a valid session
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@adpilot.local", "password": "UpdatedPass99"},
    )
    assert new_login.status_code == 200
    new_token = new_login.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200


def test_expired_and_invalid_and_superseded_tokens_rejected(recovery_env):
    client = recovery_env["client"]
    sent = recovery_env["sent_emails"]
    session_local = recovery_env["session_local"]
    _register_user(client, "carol@adpilot.local", password="CarolPass123")

    # Invalid unknown token
    invalid_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "nonexistent_valid_length_token_123456", "new_password": "NewPass123"},
    )
    assert invalid_res.status_code == 400

    # Request token #1, then supersede with token #2
    assert client.post("/api/v1/auth/forgot-password", json={"email": "carol@adpilot.local"}).status_code == 200
    token1 = _extract_token_from_email_body(sent[0]["body"])
    assert client.post("/api/v1/auth/forgot-password", json={"email": "carol@adpilot.local"}).status_code == 200
    token2 = _extract_token_from_email_body(sent[1]["body"])

    superseded_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token1, "new_password": "NewPass123"},
    )
    assert superseded_res.status_code == 400

    # Expire token #2 manually in DB
    with session_local() as db:
        rec = db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == hashlib.sha256(token2.encode("utf-8")).hexdigest()
            )
        )
        assert rec is not None
        rec.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        db.add(rec)
        db.commit()

    expired_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token2, "new_password": "NewPass123"},
    )
    assert expired_res.status_code == 400

    # Original password remains intact
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "carol@adpilot.local", "password": "CarolPass123"},
    ).status_code == 200


def test_smtp_unconfigured_and_delivery_errors_and_prod_token_guard(recovery_env):
    client = recovery_env["client"]
    monkeypatch = recovery_env["monkeypatch"]
    _register_user(client, "dave@adpilot.local", password="DavePass123")

    # Case 1: SMTP not configured -> 503 admin configuration error (for both existing & unknown email)
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "")
    get_settings.cache_clear()

    res_existing = client.post("/api/v1/auth/forgot-password", json={"email": "dave@adpilot.local"})
    res_unknown = client.post("/api/v1/auth/forgot-password", json={"email": "missing@adpilot.local"})
    assert res_existing.status_code == 503
    assert res_unknown.status_code == 503
    assert "not configured" in res_existing.json()["detail"].lower()

    # Case 2: Even if DEV_RETURN_RESET_LINK=true, production environment blocks it
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_RETURN_RESET_LINK", "true")
    get_settings.cache_clear()
    prod_res = client.post("/api/v1/auth/forgot-password", json={"email": "dave@adpilot.local"})
    assert prod_res.status_code == 503

    # Case 3: SMTP configured but raises SMTPException -> safe 503 without token exposure
    monkeypatch.setenv("SMTP_HOST", "smtp.example.local")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "noreply@adpilot.local")
    get_settings.cache_clear()

    class FailingSMTP:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            raise smtplib.SMTPConnectError(421, "Service unavailable")

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(smtplib, "SMTP", FailingSMTP)
    fail_res = client.post("/api/v1/auth/forgot-password", json={"email": "dave@adpilot.local"})
    assert fail_res.status_code == 503
    assert "dev_reset_url" not in fail_res.json()


def test_forgot_password_rate_limiting(recovery_env):
    client = recovery_env["client"]
    monkeypatch = recovery_env["monkeypatch"]
    monkeypatch.setenv("PASSWORD_RESET_RATE_LIMIT_MAX", "2")
    monkeypatch.setenv("PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS", "900")
    get_settings.cache_clear()

    assert client.post("/api/v1/auth/forgot-password", json={"email": "rate@adpilot.local"}).status_code == 200
    assert client.post("/api/v1/auth/forgot-password", json={"email": "rate@adpilot.local"}).status_code == 200
    limited = client.post("/api/v1/auth/forgot-password", json={"email": "rate@adpilot.local"})
    assert limited.status_code == 429
