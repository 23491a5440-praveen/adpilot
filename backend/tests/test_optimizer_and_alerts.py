"""Comprehensive Pytest suite for Stage 4E Smart Budget Optimizer & Stage 4F Smart Alerts."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    AdvertisingPlatform,
    Campaign,
    CampaignAlert,
    CampaignPerformanceMetric,
    User,
)
from app.services import alert_service
from app.services.optimizer_service import calculate_performance_score


@pytest.fixture()
def opt_alert_env(tmp_path: Path, monkeypatch):
    """Provide an isolated in-memory SQLite DB with rich optimizer & alert scenarios."""
    monkeypatch.setenv("ADPILOT_SETTINGS_FILE", str(tmp_path / "opt_settings.json"))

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

    today = date.today()

    with session_local() as db:
        user = User(
            full_name="Optimizer Tester",
            email="optimizer.tester@adpilot.local",
            hashed_password=hash_password("StrongPass123!"),
            is_active=True,
        )
        google = AdvertisingPlatform(code="google_ads", name="Google Ads", is_active=True)
        instagram = AdvertisingPlatform(code="instagram", name="Instagram", is_active=True)
        youtube = AdvertisingPlatform(code="youtube", name="YouTube", is_active=True)
        db.add_all([user, google, instagram, youtube])
        db.flush()
        token, _, _ = create_access_token(user_id=user.id, email=user.email)

        # 1. Strong performer (high CTR, high ROAS, low CPA, healthy pacing)
        strong = Campaign(
            user_id=user.id,
            platform_id=google.id,
            name="Winner Search Campaign",
            status="active",
            objective="conversions",
            total_budget=Decimal("1000.00"),
            daily_budget=Decimal("100.00"),
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=20),
        )
        # 2. Poor performer + overspend >= 100% + high spend low conv + low CTR + high CPA
        poor = Campaign(
            user_id=user.id,
            platform_id=instagram.id,
            name="Struggling Social Campaign",
            status="active",
            objective="conversions",
            total_budget=Decimal("500.00"),
            daily_budget=Decimal("100.00"),
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=2),  # Ending soon!
        )
        # 3. 85%-99% utilization + missing revenue
        warning_camp = Campaign(
            user_id=user.id,
            platform_id=youtube.id,
            name="Pacing Warning Video",
            status="active",
            objective="traffic",
            total_budget=Decimal("1000.00"),
            daily_budget=Decimal("100.00"),
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=15),
        )
        # 4. Active campaign with no performance metrics
        no_data = Campaign(
            user_id=user.id,
            platform_id=google.id,
            name="Fresh Active No Metrics",
            status="active",
            objective="awareness",
            total_budget=Decimal("400.00"),
            daily_budget=Decimal("50.00"),
            start_date=today,
            end_date=today + timedelta(days=10),
        )
        db.add_all([strong, poor, warning_camp, no_data])
        db.flush()

        db.add_all(
            [
                CampaignPerformanceMetric(
                    campaign_id=strong.id,
                    recorded_date=today - timedelta(days=1),
                    impressions=10000,
                    clicks=450,
                    spend=Decimal("400.00"),
                    conversions=30,
                    simulated_revenue=Decimal("2400.00"),
                    is_simulated=True,
                ),
                CampaignPerformanceMetric(
                    campaign_id=poor.id,
                    recorded_date=today - timedelta(days=1),
                    impressions=20000,
                    clicks=100,  # CTR = 0.50% (< 1.0%)
                    spend=Decimal("520.00"),  # 104% of 500 budget
                    conversions=1,  # 1% conv rate? Wait: 1/100 = 1.0%, CPA = 520 (> 55), let's make clicks=150 or conv=0?
                    simulated_revenue=Decimal("100.00"),
                    is_simulated=True,
                ),
                CampaignPerformanceMetric(
                    campaign_id=warning_camp.id,
                    recorded_date=today - timedelta(days=1),
                    impressions=8000,
                    clicks=160,
                    spend=Decimal("900.00"),  # 90% utilization
                    conversions=10,
                    simulated_revenue=Decimal("0.00"),  # Missing revenue
                    is_simulated=True,
                ),
            ]
        )
        db.commit()
        ids = {
            "strong_id": strong.id,
            "poor_id": poor.id,
            "warning_id": warning_camp.id,
            "no_data_id": no_data.id,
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
        yield {"client": client, "session_factory": session_local, "ids": ids}
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_performance_score_handles_roas_and_missing_revenue():
    score_with_roas, notes_roas = calculate_performance_score(
        ctr_pct=Decimal("4.50"),
        conversion_rate_pct=Decimal("6.67"),
        cpc=Decimal("0.89"),
        cpa=Decimal("13.33"),
        conversions=30,
        spend=Decimal("400.00"),
        roas=Decimal("6.00"),
        roas_available=True,
        utilization_pct=Decimal("40.00"),
        remaining_budget=Decimal("600.00"),
        status="active",
    )
    assert score_with_roas == 100
    assert any("ROAS 6.00x" in n for n in notes_roas)

    score_no_roas, notes_no_roas = calculate_performance_score(
        ctr_pct=Decimal("2.00"),
        conversion_rate_pct=Decimal("3.00"),
        cpc=Decimal("1.00"),
        cpa=Decimal("30.00"),
        conversions=5,
        spend=Decimal("150.00"),
        roas=None,
        roas_available=False,
        utilization_pct=Decimal("50.00"),
        remaining_budget=Decimal("150.00"),
        status="active",
    )
    assert 0 <= score_no_roas <= 100
    assert any("ROAS unavailable" in n for n in notes_no_roas)


def test_optimizer_recommendations_respect_budget_cap_and_never_mutate_db(opt_alert_env):
    client = opt_alert_env["client"]
    session_factory = opt_alert_env["session_factory"]
    ids = opt_alert_env["ids"]

    res = client.get("/api/v1/optimizer/recommendations")
    assert res.status_code == 200
    data = res.json()

    summary = data["allocation_summary"]
    assert summary["total_campaigns"] == 4
    assert summary["within_total_budget_cap"] is True
    assert Decimal(summary["total_suggested_budget"]) <= Decimal(summary["total_current_budget"])
    assert Decimal(summary["net_budget_difference"]) <= Decimal("0.00")
    assert "never modifies campaign budgets automatically" in summary["safety_notice"].lower()
    assert summary["includes_simulated_data"] is True

    by_id = {rec["campaign_id"]: rec for rec in data["recommendations"]}

    # Strong performer receives reallocation increase from trimmed campaigns
    assert by_id[ids["strong_id"]]["action"] == "increase"
    assert Decimal(by_id[ids["strong_id"]]["suggested_budget"]) > Decimal("1000.00")
    assert Decimal(by_id[ids["strong_id"]]["expected_allocation_pct"]) > Decimal(
        by_id[ids["strong_id"]]["current_allocation_pct"]
    )

    # Struggling campaign is recommended for reduction with clear explanation
    assert by_id[ids["poor_id"]]["action"] == "decrease"
    assert Decimal(by_id[ids["poor_id"]]["suggested_budget"]) < Decimal("500.00")
    assert len(by_id[ids["poor_id"]]["explanation"]) > 20

    # Campaign with no metrics gets insufficient_data and unchanged budget
    assert by_id[ids["no_data_id"]]["action"] == "insufficient_data"
    assert Decimal(by_id[ids["no_data_id"]]["budget_difference"]) == Decimal("0.00")

    # Verify DB Campaign.total_budget values were NOT mutated
    with session_factory() as db:
        strong_db = db.get(Campaign, ids["strong_id"])
        poor_db = db.get(Campaign, ids["poor_id"])
        assert strong_db.total_budget == Decimal("1000.00")
        assert poor_db.total_budget == Decimal("500.00")


def test_optimizer_does_not_exceed_budget_when_all_campaigns_are_winners(opt_alert_env):
    client = opt_alert_env["client"]
    session_factory = opt_alert_env["session_factory"]
    ids = opt_alert_env["ids"]

    # Delete poor, warning, and no_data so ONLY the strong performer remains
    with session_factory() as db:
        for cid in [ids["poor_id"], ids["warning_id"], ids["no_data_id"]]:
            db.delete(db.get(Campaign, cid))
        db.commit()

    res = client.get("/api/v1/optimizer/allocation-summary")
    assert res.status_code == 200
    summary = res.json()
    assert summary["within_total_budget_cap"] is True
    assert Decimal(summary["total_suggested_budget"]) == Decimal(summary["total_current_budget"])
    assert Decimal(summary["reallocation_pool"]) == Decimal("0.00")


def test_optimizer_single_campaign_and_not_found(opt_alert_env):
    client = opt_alert_env["client"]
    strong_id = opt_alert_env["ids"]["strong_id"]

    ok_res = client.get(f"/api/v1/optimizer/recommendations/{strong_id}")
    assert ok_res.status_code == 200
    assert ok_res.json()["campaign_id"] == strong_id

    missing_res = client.get("/api/v1/optimizer/recommendations/99999")
    assert missing_res.status_code == 404


def test_alert_rules_detect_all_conditions_and_prevent_duplicates(opt_alert_env):
    client = opt_alert_env["client"]
    session_factory = opt_alert_env["session_factory"]
    ids = opt_alert_env["ids"]

    # Add a low-conversion high-spend row on warning_camp? Actually poor_id has 1 conv on 100 clicks (1.0%).
    # Make poor_id clicks=200 (0.5% conv rate) so Rule 3 (high spend + low conversions) triggers too!
    with session_factory() as db:
        metric = db.scalar(
            select(CampaignPerformanceMetric).where(
                CampaignPerformanceMetric.campaign_id == ids["poor_id"]
            )
        )
        metric.clicks = 200  # CTR = 200/20000 = 1.0% -> let's set impressions=30000 so CTR=0.67% (<1%) & conv_rate=0.5% (<1%)
        metric.impressions = 30000
        db.commit()

    # First call evaluates and creates alerts
    first = client.get("/api/v1/alerts")
    assert first.status_code == 200
    first_data = first.json()
    alert_types = {a["alert_type"] for a in first_data["alerts"]}

    assert "budget_exhausted" in alert_types
    assert "overspend" in alert_types
    assert "high_spend_low_conversions" in alert_types
    assert "low_ctr" in alert_types
    assert "high_cpa" in alert_types
    assert "ending_soon" in alert_types
    assert "no_performance_data" in alert_types

    initial_total = first_data["total"]

    # Second GET and explicit POST /evaluate must create ZERO duplicates
    second = client.get("/api/v1/alerts")
    assert second.status_code == 200
    assert second.json()["total"] == initial_total

    eval_res = client.post("/api/v1/alerts/evaluate")
    assert eval_res.status_code == 200
    assert eval_res.json()["created_count"] == 0
    assert eval_res.json()["total_alerts"] == initial_total


def test_alert_filtering_and_mark_read(opt_alert_env):
    client = opt_alert_env["client"]
    poor_id = opt_alert_env["ids"]["poor_id"]

    all_res = client.get("/api/v1/alerts").json()
    assert all_res["unread_count"] == all_res["total"]

    # Filter by severity=critical preserves accurate total unread_count
    crit_res = client.get("/api/v1/alerts?severity=critical")
    assert crit_res.status_code == 200
    assert all(a["severity"] == "critical" for a in crit_res.json()["alerts"])
    assert crit_res.json()["unread_count"] == all_res["total"]

    # Filter by campaign_id
    camp_res = client.get(f"/api/v1/alerts?campaign_id={poor_id}")
    assert camp_res.status_code == 200
    assert all(a["campaign_id"] == poor_id for a in camp_res.json()["alerts"])

    # Mark first alert as read
    first_alert_id = all_res["alerts"][0]["id"]
    patch_res = client.patch(
        f"/api/v1/alerts/{first_alert_id}/read",
        json={"is_read": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_read"] is True

    after_res = client.get("/api/v1/alerts?evaluate=false").json()
    assert after_res["unread_count"] == all_res["total"] - 1

    # Nonexistent alert returns 404
    missing = client.patch("/api/v1/alerts/99999/read", json={"is_read": True})
    assert missing.status_code == 404
