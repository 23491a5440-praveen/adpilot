"""Comprehensive Stage 5 Pytest suite for Authentication, Authorization, and Multi-User Isolation."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models import AdvertisingPlatform, CampaignPerformanceMetric, RevokedToken, User


@pytest.fixture()
def auth_env(tmp_path: Path, monkeypatch):
    """Provide an isolated SQLite DB, isolated settings JSON, and TestClient."""
    monkeypatch.setenv("ADPILOT_SETTINGS_FILE", str(tmp_path / "auth_isolation_settings.json"))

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

    with session_local() as db:
        google = AdvertisingPlatform(code="google_ads", name="Google Ads", is_active=True)
        instagram = AdvertisingPlatform(code="instagram", name="Instagram", is_active=True)
        youtube = AdvertisingPlatform(code="youtube", name="YouTube", is_active=True)
        db.add_all([google, instagram, youtube])
        db.commit()
        platforms = {
            "google_ads": google.id,
            "instagram": instagram.id,
            "youtube": youtube.id,
        }

    def override_get_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    try:
        yield {
            "client": client,
            "session_factory": session_local,
            "platforms": platforms,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _register(client: TestClient, full_name: str, email: str, password: str = "SecurePass123") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registration_validation_argon2_hashing_and_duplicate_conflict(auth_env):
    client = auth_env["client"]
    session_factory = auth_env["session_factory"]

    # Weak password (no digits) -> 422
    weak = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Alice Smith", "email": "alice@adpilot.local", "password": "OnlyLetters"},
    )
    assert weak.status_code == 422

    # Invalid email -> 422
    bad_email = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Alice Smith", "email": "not-an-email", "password": "SecurePass123"},
    )
    assert bad_email.status_code == 422

    # Blank name -> 422
    blank_name = client.post(
        "/api/v1/auth/register",
        json={"full_name": "   ", "email": "alice@adpilot.local", "password": "SecurePass123"},
    )
    assert blank_name.status_code == 422

    # Valid registration normalizes email and hashes password with Argon2id
    created = _register(client, "  Alice Smith ", "  Alice.Smith@AdPilot.LOCAL ", "SecurePass123")
    assert created["token_type"] == "bearer"
    assert created["access_token"]
    assert created["user"]["email"] == "alice.smith@adpilot.local"
    assert created["user"]["full_name"] == "Alice Smith"
    assert "hashed_password" not in created["user"]
    assert "password" not in created["user"]

    with session_factory() as db:
        db_user = db.scalar(select(User).where(User.email == "alice.smith@adpilot.local"))
        assert db_user is not None
        assert db_user.hashed_password != "SecurePass123"
        assert db_user.hashed_password.startswith("$argon2")

    # Duplicate email (case-insensitive) -> 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Another Alice", "email": "alice.smith@adpilot.local", "password": "SecurePass123"},
    )
    assert dup.status_code == 409


def test_login_me_expired_token_and_logout_revocation(auth_env):
    client = auth_env["client"]
    session_factory = auth_env["session_factory"]

    reg = _register(client, "Bob Jones", "bob@adpilot.local", "MySecret99")
    user_id = reg["user"]["id"]

    # Wrong password -> 401
    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@adpilot.local", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401

    # Nonexistent email -> 401
    missing_user = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@adpilot.local", "password": "MySecret99"},
    )
    assert missing_user.status_code == 401

    # Valid login -> 200
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "BOB@adpilot.local", "password": "MySecret99"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    # /me returns authenticated user
    me_res = client.get("/api/v1/auth/me", headers=_auth_headers(token))
    assert me_res.status_code == 200
    assert me_res.json()["id"] == user_id
    assert me_res.json()["email"] == "bob@adpilot.local"

    # Expired token -> 401
    expired_token, _, _ = create_access_token(
        user_id=user_id,
        email="bob@adpilot.local",
        expires_delta=timedelta(minutes=-5),
    )
    exp_res = client.get("/api/v1/auth/me", headers=_auth_headers(expired_token))
    assert exp_res.status_code == 401
    assert "expired" in exp_res.json()["detail"].lower()

    # Tampered/malformed token -> 401
    bad_tok = client.get("/api/v1/auth/me", headers=_auth_headers("invalid.jwt.token"))
    assert bad_tok.status_code == 401

    # Insert an already-expired RevokedToken and verify logout prunes it
    with session_factory() as db:
        db.add(
            RevokedToken(
                jti="stale-expired-jti",
                expires_at=timedelta(minutes=-10) + __import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ).replace(tzinfo=None),
            )
        )
        db.commit()

    # Logout revokes current token server-side -> subsequent calls with same token fail with 401
    logout_res = client.post("/api/v1/auth/logout", headers=_auth_headers(token))
    assert logout_res.status_code == 200

    with session_factory() as db:
        assert db.scalar(select(RevokedToken).where(RevokedToken.jti == "stale-expired-jti")) is None

    after_logout_me = client.get("/api/v1/auth/me", headers=_auth_headers(token))
    assert after_logout_me.status_code == 401
    after_logout_camps = client.get("/api/v1/campaigns", headers=_auth_headers(token))
    assert after_logout_camps.status_code == 401

    # Inactive user cannot log in -> 401
    with session_factory() as db:
        user_db = db.get(User, user_id)
        user_db.is_active = False
        db.commit()

    inactive_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@adpilot.local", "password": "MySecret99"},
    )
    assert inactive_login.status_code == 401


def test_all_private_endpoints_require_authentication(auth_env):
    client = auth_env["client"]

    protected_requests = [
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/auth/logout"),
        ("GET", "/api/v1/campaigns"),
        ("POST", "/api/v1/campaigns"),
        ("GET", "/api/v1/campaigns/1"),
        ("PUT", "/api/v1/campaigns/1"),
        ("DELETE", "/api/v1/campaigns/1"),
        ("GET", "/api/v1/analytics/overview"),
        ("GET", "/api/v1/analytics/campaign-performance"),
        ("GET", "/api/v1/analytics/campaign-comparison"),
        ("GET", "/api/v1/analytics/budget-summary"),
        ("GET", "/api/v1/optimizer/recommendations"),
        ("GET", "/api/v1/optimizer/recommendations/1"),
        ("GET", "/api/v1/optimizer/allocation-summary"),
        ("GET", "/api/v1/alerts"),
        ("POST", "/api/v1/alerts/evaluate"),
        ("PATCH", "/api/v1/alerts/1/read"),
        ("GET", "/api/v1/reports/summary"),
        ("GET", "/api/v1/reports/export/campaigns.csv"),
        ("GET", "/api/v1/reports/export/platforms.csv"),
        ("GET", "/api/v1/reports/export/spending.csv"),
        ("GET", "/api/v1/settings"),
        ("PUT", "/api/v1/settings"),
        ("GET", "/api/v1/platforms"),
        ("PATCH", "/api/v1/platforms/1"),
    ]

    for method, path in protected_requests:
        res = client.request(method, path)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code} instead of 401"

    # Public endpoints remain accessible without auth
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/health").status_code == 200


def test_strict_multi_user_data_isolation_across_all_domains(auth_env):
    client = auth_env["client"]
    session_factory = auth_env["session_factory"]
    google_id = auth_env["platforms"]["google_ads"]

    user_a = _register(client, "User Alpha", "alpha@adpilot.local", "AlphaPass123")
    user_b = _register(client, "User Beta", "beta@adpilot.local", "BetaPass123")
    hdr_a = _auth_headers(user_a["access_token"])
    hdr_b = _auth_headers(user_b["access_token"])

    # User A creates a campaign with an ending-soon overspending metric
    today = date.today()
    camp_a = client.post(
        "/api/v1/campaigns",
        headers=hdr_a,
        json={
            "name": "Alpha Private Campaign",
            "platform_id": google_id,
            "objective": "conversions",
            "status": "active",
            "total_budget": "1000.00",
            "daily_budget": "100.00",
            "start_date": (today - timedelta(days=5)).isoformat(),
            "end_date": (today + timedelta(days=2)).isoformat(),
        },
    )
    assert camp_a.status_code == 201
    camp_a_id = camp_a.json()["id"]

    with session_factory() as db:
        db.add(
            CampaignPerformanceMetric(
                campaign_id=camp_a_id,
                recorded_date=today - timedelta(days=1),
                impressions=10000,
                clicks=400,
                spend=Decimal("950.00"),
                conversions=20,
                simulated_revenue=Decimal("3200.00"),
                is_simulated=True,
            )
        )
        db.commit()

    # Trigger alert creation for User A
    alerts_a = client.get("/api/v1/alerts", headers=hdr_a)
    assert alerts_a.status_code == 200
    assert alerts_a.json()["total"] > 0
    alert_a_id = alerts_a.json()["alerts"][0]["id"]

    # User A customizes personal settings
    put_a = client.put(
        "/api/v1/settings",
        headers=hdr_a,
        json={
            "preferences": {
                "currency": "USD",
                "date_format": "DD/MM/YYYY",
                "default_date_range": "last_7_days",
                "notifications_enabled": False,
                "email_digest_enabled": True,
            },
            "thresholds": {
                "budget_warning_pct": "75.00",
                "budget_critical_pct": "90.00",
                "low_ctr_threshold": "1.50",
                "high_cpa_threshold": "40.00",
                "high_spend_threshold": "300.00",
            },
        },
    )
    assert put_a.status_code == 200

    # --- Verify User B sees ZERO of User A's data across every domain ---
    # 1. Campaigns list, detail, update, delete
    assert client.get("/api/v1/campaigns", headers=hdr_b).json()["pagination"]["total"] == 0
    assert client.get(f"/api/v1/campaigns/{camp_a_id}", headers=hdr_b).status_code == 404
    assert (
        client.put(f"/api/v1/campaigns/{camp_a_id}", headers=hdr_b, json={"name": "Hijacked"}).status_code
        == 404
    )
    assert client.delete(f"/api/v1/campaigns/{camp_a_id}", headers=hdr_b).status_code == 404

    # 2. Analytics
    overview_b = client.get("/api/v1/analytics/overview", headers=hdr_b).json()
    assert overview_b["total_campaigns"] == 0
    assert Decimal(overview_b["total_spend"]) == Decimal("0.00")
    assert client.get("/api/v1/analytics/campaign-performance", headers=hdr_b).json()["series"] == []
    assert client.get("/api/v1/analytics/campaign-comparison", headers=hdr_b).json()["campaigns"] == []
    assert client.get("/api/v1/analytics/budget-summary", headers=hdr_b).json()["total_campaigns"] == 0

    # 3. Optimizer
    assert client.get("/api/v1/optimizer/recommendations", headers=hdr_b).json()["recommendations"] == []
    assert (
        client.get(f"/api/v1/optimizer/recommendations/{camp_a_id}", headers=hdr_b).status_code
        == 404
    )
    assert client.get("/api/v1/optimizer/allocation-summary", headers=hdr_b).json()["total_campaigns"] == 0

    # 4. Alerts
    alerts_b = client.get("/api/v1/alerts", headers=hdr_b).json()
    assert alerts_b["total"] == 0
    assert (
        client.patch(f"/api/v1/alerts/{alert_a_id}/read", headers=hdr_b, json={"is_read": True}).status_code
        == 404
    )

    # 5. Reports & CSV exports
    reports_b = client.get("/api/v1/reports/summary", headers=hdr_b).json()
    assert reports_b["campaign_reports"] == []
    assert reports_b["platform_reports"] == []
    csv_b = client.get("/api/v1/reports/export/campaigns.csv", headers=hdr_b)
    assert "Alpha Private Campaign" not in csv_b.text

    # 6. Platforms counts scoped to current user
    plats_b = client.get("/api/v1/platforms", headers=hdr_b).json()["platforms"]
    assert all(p["campaign_count"] == 0 for p in plats_b)

    # 7. Settings remain isolated defaults (INR) for User B
    settings_b = client.get("/api/v1/settings", headers=hdr_b).json()
    assert settings_b["preferences"]["currency"] == "INR"
    assert Decimal(settings_b["thresholds"]["budget_warning_pct"]) == Decimal("85.00")

    # Confirm User A's campaign & settings remained completely untouched
    camp_a_still = client.get(f"/api/v1/campaigns/{camp_a_id}", headers=hdr_a)
    assert camp_a_still.status_code == 200
    assert camp_a_still.json()["name"] == "Alpha Private Campaign"


def test_complete_end_to_end_authenticated_user_workflow(auth_env):
    """Exercise all Stage 1-5 capabilities in sequence for a newly registered user."""
    client = auth_env["client"]
    session_factory = auth_env["session_factory"]
    instagram_id = auth_env["platforms"]["instagram"]

    # 1. Register new user
    reg = _register(client, "Priya Nair", "priya@adpilot.local", "AdPilot2026")
    headers = _auth_headers(reg["access_token"])

    # 2. Confirm brand-new account starts cleanly with 0 campaigns
    assert client.get("/api/v1/campaigns", headers=headers).json()["pagination"]["total"] == 0

    # 3. Create campaign
    today = date.today()
    created = client.post(
        "/api/v1/campaigns",
        headers=headers,
        json={
            "name": "Diwali Reels Booster",
            "platform_id": instagram_id,
            "objective": "conversions",
            "status": "active",
            "total_budget": "5000.00",
            "daily_budget": "500.00",
            "start_date": (today - timedelta(days=3)).isoformat(),
            "end_date": (today + timedelta(days=10)).isoformat(),
        },
    )
    assert created.status_code == 201
    cid = created.json()["id"]

    # 4. Update campaign
    updated = client.put(
        f"/api/v1/campaigns/{cid}",
        headers=headers,
        json={"name": "Diwali Reels Booster Pro", "total_budget": "6000.00"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Diwali Reels Booster Pro"

    # 5. Record simulated metrics
    with session_factory() as db:
        db.add(
            CampaignPerformanceMetric(
                campaign_id=cid,
                recorded_date=today - timedelta(days=1),
                impressions=12000,
                clicks=480,
                spend=Decimal("600.00"),
                conversions=24,
                simulated_revenue=Decimal("2400.00"),
                is_simulated=True,
            )
        )
        db.commit()

    # 6. Analytics overview & comparison
    overview = client.get("/api/v1/analytics/overview", headers=headers).json()
    assert overview["total_campaigns"] == 1
    assert Decimal(overview["total_spend"]) == Decimal("600.00")
    assert Decimal(overview["roas"]) == Decimal("4.00")

    # 7. Optimizer recommendations (budget never mutated automatically)
    recs = client.get("/api/v1/optimizer/recommendations", headers=headers).json()
    assert recs["allocation_summary"]["total_campaigns"] == 1
    assert Decimal(recs["recommendations"][0]["current_budget"]) == Decimal("6000.00")

    # 8. Evaluate alerts -> none critical/overspend, so let's evaluate and verify 200
    eval_res = client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res.status_code == 200

    # 9. Reports summary & CSV export
    rep = client.get("/api/v1/reports/summary", headers=headers).json()
    assert len(rep["campaign_reports"]) == 1
    assert rep["campaign_reports"][0]["campaign_name"] == "Diwali Reels Booster Pro"
    csv_res = client.get("/api/v1/reports/export/campaigns.csv", headers=headers)
    assert csv_res.status_code == 200
    assert "Diwali Reels Booster Pro" in csv_res.text

    # 10. Save user settings
    put_settings = client.put(
        "/api/v1/settings",
        headers=headers,
        json={
            "preferences": {
                "currency": "INR",
                "date_format": "DD/MM/YYYY",
                "default_date_range": "last_30_days",
                "notifications_enabled": True,
                "email_digest_enabled": True,
            },
            "thresholds": {
                "budget_warning_pct": "85.00",
                "budget_critical_pct": "100.00",
                "low_ctr_threshold": "1.00",
                "high_cpa_threshold": "55.00",
                "high_spend_threshold": "200.00",
            },
        },
    )
    assert put_settings.status_code == 200
    assert put_settings.json()["preferences"]["email_digest_enabled"] is True

    # 11. Logout & verify token rejection
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/campaigns", headers=headers).status_code == 401

    # 12. Re-login & confirm persisted user data is intact
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "priya@adpilot.local", "password": "AdPilot2026"},
    )
    assert relogin.status_code == 200
    new_headers = _auth_headers(relogin.json()["access_token"])
    persisted = client.get(f"/api/v1/campaigns/{cid}", headers=new_headers)
    assert persisted.status_code == 200
    assert Decimal(persisted.json()["total_budget"]) == Decimal("6000.00")
