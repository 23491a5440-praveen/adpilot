"""Pytest suite for Stage 4G Reports & CSV Export and Stage 4H Settings & Platforms."""

import csv
from datetime import date
from decimal import Decimal
import io
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AdvertisingPlatform, Campaign, CampaignPerformanceMetric, User


@pytest.fixture()
def reports_settings_env(tmp_path: Path, monkeypatch):
    """Provide isolated SQLite DB and isolated settings JSON file."""
    settings_file = tmp_path / "test_settings.json"
    monkeypatch.setenv("ADPILOT_SETTINGS_FILE", str(settings_file))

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
        user = User(
            full_name="Reports Tester",
            email="reports.tester@adpilot.local",
            hashed_password=hash_password("StrongPass123!"),
            is_active=True,
        )
        google = AdvertisingPlatform(code="google_ads", name="Google Ads", is_active=True)
        instagram = AdvertisingPlatform(code="instagram", name="Instagram", is_active=True)
        youtube = AdvertisingPlatform(code="youtube", name="YouTube", is_active=True)
        db.add_all([user, google, instagram, youtube])
        db.flush()
        token, _, _ = create_access_token(user_id=user.id, email=user.email)

        c1 = Campaign(
            user_id=user.id,
            platform_id=google.id,
            name='Search, "Brand" & Promo',  # Comma & quotes to verify RFC-4180 CSV escaping
            status="active",
            objective="conversions",
            total_budget=Decimal("2000.00"),
            daily_budget=Decimal("200.00"),
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
        c2 = Campaign(
            user_id=user.id,
            platform_id=instagram.id,
            name="Instagram Stories",
            status="paused",
            objective="awareness",
            total_budget=Decimal("1000.00"),
            daily_budget=Decimal("100.00"),
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
        db.add_all([c1, c2])
        db.flush()

        db.add_all(
            [
                CampaignPerformanceMetric(
                    campaign_id=c1.id,
                    recorded_date=date(2026, 11, 10),
                    impressions=4000,
                    clicks=200,
                    spend=Decimal("400.00"),
                    conversions=20,
                    simulated_revenue=Decimal("1600.00"),
                    is_simulated=True,
                ),
                CampaignPerformanceMetric(
                    campaign_id=c2.id,
                    recorded_date=date(2026, 11, 11),
                    impressions=5000,
                    clicks=100,
                    spend=Decimal("300.00"),
                    conversions=0,
                    simulated_revenue=Decimal("0.00"),  # Revenue unavailable -> ROAS unavailable
                    is_simulated=True,
                ),
            ]
        )
        db.commit()
        ids = {
            "google_id": google.id,
            "instagram_id": instagram.id,
            "youtube_id": youtube.id,
            "c1_id": c1.id,
            "c2_id": c2.id,
        }

    def override_get_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    client.headers["Authorization"] = f"Bearer {token}"

    try:
        yield {
            "client": client,
            "session_factory": session_local,
            "ids": ids,
            "settings_file": settings_file,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_reports_summary_calculations_and_filters(reports_settings_env):
    client = reports_settings_env["client"]

    res = client.get("/api/v1/reports/summary")
    assert res.status_code == 200
    data = res.json()

    assert len(data["campaign_reports"]) == 2
    # Platforms with campaigns: Google Ads and Instagram (YouTube has 0 campaigns so not fabricated)
    assert len(data["platform_reports"]) == 2

    spending = data["spending_report"]
    assert Decimal(spending["total_budget"]) == Decimal("3000.00")
    assert Decimal(spending["total_spend"]) == Decimal("700.00")
    assert Decimal(spending["remaining_budget"]) == Decimal("2300.00")
    assert len(spending["daily_trend"]) == 2

    # Platform filter
    ig_res = client.get("/api/v1/reports/summary?platform=instagram")
    assert ig_res.status_code == 200
    ig_data = ig_res.json()
    assert len(ig_data["campaign_reports"]) == 1
    assert ig_data["campaign_reports"][0]["roas_available"] is False
    assert ig_data["campaign_reports"][0]["roas"] is None

    # Date filter
    date_res = client.get(
        "/api/v1/reports/summary?start_date=2026-11-10&end_date=2026-11-10"
    )
    assert date_res.status_code == 200
    assert Decimal(date_res.json()["spending_report"]["total_spend"]) == Decimal("400.00")

    # Invalid date range
    bad_dates = client.get(
        "/api/v1/reports/summary?start_date=2026-11-20&end_date=2026-11-10"
    )
    assert bad_dates.status_code == 422


def test_csv_exports_format_escape_and_include_date_range(reports_settings_env):
    client = reports_settings_env["client"]

    # 1. Campaigns CSV with date range & special characters
    camp_csv = client.get(
        "/api/v1/reports/export/campaigns.csv?start_date=2026-11-01&end_date=2026-11-30"
    )
    assert camp_csv.status_code == 200
    assert "text/csv" in camp_csv.headers["content-type"]
    assert "2026-11-01_to_2026-11-30" in camp_csv.headers["content-disposition"]

    rows = list(csv.reader(io.StringIO(camp_csv.text)))
    assert rows[0][0] == "campaign_id"
    assert len(rows) == 3  # header + 2 campaigns
    assert rows[1][1] == 'Search, "Brand" & Promo'
    assert rows[1][5] == "400.00"
    assert rows[1][16] == "4.00"  # ROAS 1600/400
    assert rows[2][17] == "unavailable"

    # 2. Platforms CSV
    plat_csv = client.get("/api/v1/reports/export/platforms.csv")
    assert plat_csv.status_code == 200
    plat_rows = list(csv.reader(io.StringIO(plat_csv.text)))
    assert plat_rows[0][0] == "platform_id"
    assert len(plat_rows) == 3

    # 3. Spending CSV
    spend_csv = client.get("/api/v1/reports/export/spending.csv")
    assert spend_csv.status_code == 200
    spend_rows = list(csv.reader(io.StringIO(spend_csv.text)))
    assert spend_rows[1][0] == "overall_total"
    assert spend_rows[1][5] == "700.00"


def test_reports_empty_database_handled_cleanly(reports_settings_env):
    client = reports_settings_env["client"]
    session_factory = reports_settings_env["session_factory"]

    with session_factory() as db:
        db.query(CampaignPerformanceMetric).delete()
        db.query(Campaign).delete()
        db.commit()

    res = client.get("/api/v1/reports/summary")
    assert res.status_code == 200
    assert res.json()["campaign_reports"] == []
    assert res.json()["platform_reports"] == []

    csv_res = client.get("/api/v1/reports/export/campaigns.csv")
    assert csv_res.status_code == 200
    rows = list(csv.reader(io.StringIO(csv_res.text)))
    assert len(rows) == 1  # Header row only


def test_settings_defaults_validation_and_persistence(reports_settings_env):
    client = reports_settings_env["client"]
    settings_file = reports_settings_env["settings_file"]

    # Default currency must be INR
    initial = client.get("/api/v1/settings")
    assert initial.status_code == 200
    assert initial.json()["preferences"]["currency"] == "INR"
    assert Decimal(initial.json()["thresholds"]["budget_warning_pct"]) == Decimal("85.00")

    # Invalid: budget_warning_pct >= budget_critical_pct
    invalid = client.put(
        "/api/v1/settings",
        json={
            "preferences": {
                "currency": "INR",
                "date_format": "DD/MM/YYYY",
                "default_date_range": "last_30_days",
                "notifications_enabled": True,
                "email_digest_enabled": False,
            },
            "thresholds": {
                "budget_warning_pct": "105.00",
                "budget_critical_pct": "100.00",
                "low_ctr_threshold": "1.20",
                "high_cpa_threshold": "60.00",
                "high_spend_threshold": "250.00",
            },
        },
    )
    assert invalid.status_code == 422

    # Valid save persists to file and survives subsequent GET
    saved = client.put(
        "/api/v1/settings",
        json={
            "preferences": {
                "currency": "USD",
                "date_format": "DD/MM/YYYY",
                "default_date_range": "last_7_days",
                "notifications_enabled": False,
                "email_digest_enabled": True,
            },
            "thresholds": {
                "budget_warning_pct": "80.00",
                "budget_critical_pct": "95.00",
                "low_ctr_threshold": "1.50",
                "high_cpa_threshold": "45.00",
                "high_spend_threshold": "300.00",
            },
        },
    )
    assert saved.status_code == 200
    assert settings_file.exists()

    reloaded = client.get("/api/v1/settings")
    assert reloaded.status_code == 200
    assert reloaded.json()["preferences"]["currency"] == "USD"
    assert reloaded.json()["preferences"]["date_format"] == "DD/MM/YYYY"
    assert Decimal(reloaded.json()["thresholds"]["budget_warning_pct"]) == Decimal("80.00")


def test_platforms_listing_and_safe_status_toggle(reports_settings_env):
    client = reports_settings_env["client"]
    youtube_id = reports_settings_env["ids"]["youtube_id"]

    res = client.get("/api/v1/platforms")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    by_code = {p["code"]: p for p in data["platforms"]}
    assert by_code["google_ads"]["campaign_count"] == 1
    assert by_code["youtube"]["campaign_count"] == 0

    toggled = client.patch(f"/api/v1/platforms/{youtube_id}", json={"is_active": False})
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    missing = client.patch("/api/v1/platforms/99999", json={"is_active": True})
    assert missing.status_code == 404


def test_csv_export_exposes_content_disposition_cors_header(reports_settings_env):
    client = reports_settings_env["client"]
    res = client.get(
        "/api/v1/reports/export/campaigns.csv",
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 200
    assert "Content-Disposition" in res.headers.get("access-control-expose-headers", "")
