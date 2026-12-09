"""Comprehensive Pytest suite for Stage 4C Advertising Analytics Engine."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AdvertisingPlatform, Campaign, CampaignPerformanceMetric, User
from app.services.analytics_calculator import (
    calculate_budget_utilization,
    calculate_conversion_rate,
    calculate_cpa,
    calculate_cpc,
    calculate_ctr,
    calculate_roas,
    compute_metric_totals,
)
from app.utils.exceptions import DomainValidationError


@pytest.fixture()
def analytics_env():
    """Provide an isolated in-memory SQLite DB with seeded test campaigns & metrics."""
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
            full_name="Analytics Tester",
            email="analytics.tester@adpilot.local",
            hashed_password=hash_password("StrongPass123!"),
            is_active=True,
        )
        google = AdvertisingPlatform(code="google_ads", name="Google Ads", is_active=True)
        instagram = AdvertisingPlatform(code="instagram", name="Instagram", is_active=True)
        db.add_all([user, google, instagram])
        db.flush()
        token, _, _ = create_access_token(user_id=user.id, email=user.email)
        user_id = user.id

        c1 = Campaign(
            user_id=user.id,
            platform_id=google.id,
            name="Google Search Alpha",
            status="active",
            objective="conversions",
            total_budget=Decimal("1000.00"),
            daily_budget=Decimal("100.00"),
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
        c2 = Campaign(
            user_id=user.id,
            platform_id=instagram.id,
            name="Instagram Stories Overspend",
            status="paused",
            objective="awareness",
            total_budget=Decimal("500.00"),
            daily_budget=Decimal("100.00"),
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
        c3 = Campaign(
            user_id=user.id,
            platform_id=google.id,
            name="Draft Campaign No Metrics",
            status="draft",
            objective="traffic",
            total_budget=Decimal("500.00"),
            daily_budget=Decimal("50.00"),
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 15),
        )
        db.add_all([c1, c2, c3])
        db.flush()

        db.add_all(
            [
                CampaignPerformanceMetric(
                    campaign_id=c1.id,
                    recorded_date=date(2026, 11, 10),
                    impressions=2000,
                    clicks=100,
                    spend=Decimal("200.00"),
                    conversions=10,
                    simulated_revenue=Decimal("800.00"),
                    is_simulated=True,
                ),
                CampaignPerformanceMetric(
                    campaign_id=c1.id,
                    recorded_date=date(2026, 11, 11),
                    impressions=3000,
                    clicks=150,
                    spend=Decimal("300.00"),
                    conversions=15,
                    simulated_revenue=Decimal("1200.00"),
                    is_simulated=True,
                ),
                # c2: overspend (450/500 = 90%) and zero revenue recorded
                CampaignPerformanceMetric(
                    campaign_id=c2.id,
                    recorded_date=date(2026, 11, 11),
                    impressions=5000,
                    clicks=50,
                    spend=Decimal("450.00"),
                    conversions=0,
                    simulated_revenue=Decimal("0.00"),
                    is_simulated=True,
                ),
            ]
        )
        db.commit()
        ids = {
            "google_id": google.id,
            "instagram_id": instagram.id,
            "c1_id": c1.id,
            "c2_id": c2.id,
            "c3_id": c3.id,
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
            "user_id": user_id,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_calculator_formulas_and_zero_division_safety():
    # Normal calculations
    assert calculate_ctr(250, 5000) == Decimal("5.00")
    assert calculate_cpc(Decimal("500.00"), 250) == Decimal("2.00")
    assert calculate_cpa(Decimal("500.00"), 25) == Decimal("20.00")
    assert calculate_conversion_rate(25, 250) == Decimal("10.00")
    assert calculate_budget_utilization(Decimal("950.00"), Decimal("2000.00")) == Decimal("47.50")
    roas, available, note = calculate_roas(Decimal("2000.00"), Decimal("500.00"))
    assert roas == Decimal("4.00")
    assert available is True
    assert note is None

    # Division-by-zero cases
    assert calculate_ctr(0, 0) == Decimal("0.00")
    assert calculate_cpc(Decimal("100.00"), 0) is None
    assert calculate_cpa(Decimal("100.00"), 0) is None
    assert calculate_conversion_rate(0, 0) == Decimal("0.00")
    assert calculate_budget_utilization(Decimal("100.00"), Decimal("0.00")) == Decimal("0.00")

    zero_totals = compute_metric_totals(
        impressions=0,
        clicks=0,
        conversions=0,
        spend=Decimal("0.00"),
        revenue=Decimal("0.00"),
    )
    assert zero_totals.ctr_pct == Decimal("0.00")
    assert zero_totals.cpc is None
    assert zero_totals.cpa is None
    assert zero_totals.roas is None
    assert zero_totals.roas_available is False
    assert "cannot be calculated" in zero_totals.roas_note.lower()

    # Negative inputs must be rejected cleanly
    with pytest.raises(DomainValidationError):
        calculate_cpc(Decimal("-10.00"), 10)
    with pytest.raises(DomainValidationError):
        calculate_cpa(Decimal("-5.00"), 2)
    with pytest.raises(DomainValidationError):
        calculate_ctr(-1, 100)
    with pytest.raises(DomainValidationError):
        calculate_budget_utilization(Decimal("50.00"), Decimal("-100.00"))
    with pytest.raises(DomainValidationError):
        compute_metric_totals(
            impressions=100,
            clicks=10,
            conversions=1,
            spend=Decimal("-1.00"),
            revenue=Decimal("10.00"),
        )


def test_analytics_overview_aggregates_all_campaigns_and_metrics(analytics_env):
    client = analytics_env["client"]
    res = client.get("/api/v1/analytics/overview")
    assert res.status_code == 200
    data = res.json()

    # 3 campaigns total (1 active), budget = 1000 + 500 + 500 = 2000
    assert data["total_campaigns"] == 3
    assert data["active_campaigns"] == 1
    assert Decimal(data["total_budget"]) == Decimal("2000.00")
    # Spend = 200 + 300 + 450 = 950
    assert Decimal(data["total_spend"]) == Decimal("950.00")
    assert Decimal(data["remaining_budget"]) == Decimal("1050.00")
    assert Decimal(data["budget_utilization_pct"]) == Decimal("47.50")

    # Impressions = 10000, Clicks = 300, Conversions = 25, Revenue = 2000
    assert data["total_impressions"] == 10000
    assert data["total_clicks"] == 300
    assert data["total_conversions"] == 25
    assert Decimal(data["ctr_pct"]) == Decimal("3.00")
    assert Decimal(data["cpc"]) == Decimal("3.17")
    assert Decimal(data["cpa"]) == Decimal("38.00")
    assert Decimal(data["conversion_rate_pct"]) == Decimal("8.33")
    assert Decimal(data["revenue"]) == Decimal("2000.00")
    assert Decimal(data["roas"]) == Decimal("2.11")
    assert data["roas_available"] is True
    assert data["includes_simulated_data"] is True
    assert "simulated" in data["data_source_note"].lower()


def test_analytics_missing_revenue_reports_roas_unavailable(analytics_env):
    client = analytics_env["client"]
    c2_id = analytics_env["ids"]["c2_id"]

    # c2 has spend=450, clicks=50, conversions=0, revenue=0.00
    res = client.get(f"/api/v1/analytics/overview?campaign_id={c2_id}")
    assert res.status_code == 200
    data = res.json()

    assert Decimal(data["total_spend"]) == Decimal("450.00")
    assert data["cpa"] is None
    assert Decimal(data["revenue"]) == Decimal("0.00")
    assert data["roas"] is None
    assert data["roas_available"] is False
    assert "cannot be calculated" in data["roas_note"].lower()


def test_analytics_date_and_platform_filters(analytics_env):
    client = analytics_env["client"]

    # Date filter for 2026-11-10 only (only c1 has metrics on 11-10)
    date_res = client.get(
        "/api/v1/analytics/overview?start_date=2026-11-10&end_date=2026-11-10"
    )
    assert date_res.status_code == 200
    d = date_res.json()
    # All 3 campaigns still counted in total_budget, while spend is filtered to 11-10
    assert d["total_campaigns"] == 3
    assert Decimal(d["total_spend"]) == Decimal("200.00")
    assert d["total_clicks"] == 100
    assert d["date_range"] == {"start_date": "2026-11-10", "end_date": "2026-11-10"}

    # Platform filter for google_ads (c1 + c3 -> budget 1500, spend 500)
    plat_res = client.get("/api/v1/analytics/overview?platform=google_ads")
    assert plat_res.status_code == 200
    p = plat_res.json()
    assert p["total_campaigns"] == 2
    assert Decimal(p["total_budget"]) == Decimal("1500.00")
    assert Decimal(p["total_spend"]) == Decimal("500.00")

    # Invalid date range rejected cleanly
    bad_dates = client.get(
        "/api/v1/analytics/overview?start_date=2026-11-20&end_date=2026-11-10"
    )
    assert bad_dates.status_code == 422
    assert "end_date" in bad_dates.json()["detail"]


def test_campaign_performance_time_series_endpoint(analytics_env):
    client = analytics_env["client"]

    res = client.get("/api/v1/analytics/campaign-performance")
    assert res.status_code == 200
    data = res.json()

    assert len(data["series"]) == 2
    assert data["series"][0]["recorded_date"] == "2026-11-10"
    assert data["series"][0]["clicks"] == 100
    assert data["series"][1]["recorded_date"] == "2026-11-11"
    # Nov 11 combines c1 (150) + c2 (50) = 200 clicks, spend 300 + 450 = 750
    assert data["series"][1]["clicks"] == 200
    assert Decimal(data["series"][1]["spend"]) == Decimal("750.00")
    assert Decimal(data["total_spend"]) == Decimal("950.00")


def test_campaign_comparison_endpoint_and_campaign_ids_filter(analytics_env):
    client = analytics_env["client"]
    c1_id = analytics_env["ids"]["c1_id"]
    c3_id = analytics_env["ids"]["c3_id"]

    res = client.get(
        f"/api/v1/analytics/campaign-comparison?campaign_ids={c1_id}&campaign_ids={c3_id}"
    )
    assert res.status_code == 200
    data = res.json()

    assert len(data["campaigns"]) == 2
    # Sorted by spend DESC -> c1 (500) before c3 (0)
    first, second = data["campaigns"]
    assert first["campaign_id"] == c1_id
    assert Decimal(first["spend"]) == Decimal("500.00")
    assert Decimal(first["roas"]) == Decimal("4.00")

    assert second["campaign_id"] == c3_id
    assert Decimal(second["spend"]) == Decimal("0.00")
    assert second["roas"] is None
    assert second["roas_available"] is False


def test_budget_summary_endpoint_groups_platforms_statuses_and_overspend(analytics_env):
    client = analytics_env["client"]

    res = client.get("/api/v1/analytics/budget-summary")
    assert res.status_code == 200
    data = res.json()

    assert data["total_campaigns"] == 3
    assert Decimal(data["total_budget"]) == Decimal("2000.00")
    assert Decimal(data["total_spend"]) == Decimal("950.00")
    assert len(data["by_platform"]) == 2
    assert len(data["by_status"]) == 3

    # c2 spent 450 of 500 (90% >= 85%) -> flagged in overspending_campaigns
    assert len(data["overspending_campaigns"]) == 1
    assert data["overspending_campaigns"][0]["campaign_name"] == "Instagram Stories Overspend"
    assert Decimal(data["overspending_campaigns"][0]["budget_utilization_pct"]) == Decimal("90.00")


def test_analytics_respects_non_simulated_flag_and_handles_empty_db(analytics_env):
    client = analytics_env["client"]
    session_factory = analytics_env["session_factory"]

    # Clear all rows to verify empty database handling
    with session_factory() as db:
        db.query(CampaignPerformanceMetric).delete()
        db.query(Campaign).delete()
        db.commit()

    empty_res = client.get("/api/v1/analytics/overview")
    assert empty_res.status_code == 200
    empty_data = empty_res.json()
    assert empty_data["total_campaigns"] == 0
    assert empty_data["includes_simulated_data"] is False
    assert empty_data["roas_available"] is False

    # Insert one non-simulated campaign + metric
    with session_factory() as db:
        platform = db.query(AdvertisingPlatform).first()
        c = Campaign(
            user_id=analytics_env["user_id"],
            platform_id=platform.id,
            name="Real Flag Test",
            status="active",
            objective="conversions",
            total_budget=Decimal("1000.00"),
            daily_budget=Decimal("100.00"),
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
        )
        db.add(c)
        db.flush()
        db.add(
            CampaignPerformanceMetric(
                campaign_id=c.id,
                recorded_date=date(2026, 11, 5),
                impressions=1000,
                clicks=100,
                spend=Decimal("50.00"),
                conversions=5,
                simulated_revenue=Decimal("250.00"),
                is_simulated=False,
            )
        )
        db.commit()

    real_res = client.get("/api/v1/analytics/overview")
    assert real_res.status_code == 200
    assert real_res.json()["includes_simulated_data"] is False
