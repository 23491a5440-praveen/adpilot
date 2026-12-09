"""Tests for Stage 2 SQLAlchemy models, relationships, constraints, migrations, and seeder."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base
from app.core.security import hash_password
from app.db.seed import seed_database
from app.models import (
    AdvertisingPlatform,
    BudgetRecommendation,
    Campaign,
    CampaignAlert,
    CampaignPerformanceMetric,
    User,
)


@pytest.fixture()
def db_session() -> Session:
    """Create an isolated in-memory SQLite database with FK enforcement enabled."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _create_sample_platform(db: Session, code: str = "google_ads", name: str = "Google Ads") -> AdvertisingPlatform:
    platform = AdvertisingPlatform(code=code, name=name, description="Test platform")
    db.add(platform)
    db.commit()
    db.refresh(platform)
    return platform


def _create_sample_user(db: Session, email: str = "tester@adpilot.local") -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing
    user = User(
        full_name="Test User",
        email=email,
        hashed_password=hash_password("StrongPass123!"),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_sample_campaign(
    db: Session,
    platform_id: int,
    name: str = "Test Campaign",
    user_id: int | None = None,
) -> Campaign:
    if user_id is None:
        user_id = _create_sample_user(db).id
    campaign = Campaign(
        user_id=user_id,
        platform_id=platform_id,
        name=name,
        status="active",
        objective="conversions",
        total_budget=Decimal("1000.00"),
        daily_budget=Decimal("100.00"),
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 30),
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return campaign


def test_alembic_initial_migration_creates_all_tables(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "migration_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    # Clear cached settings so monkeypatched DATABASE_URL is picked up by Alembic env.py
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        backend_dir = Path(__file__).resolve().parents[1]
        alembic_cfg = Config(str(backend_dir / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

        command.upgrade(alembic_cfg, "head")

        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        table_names = set(inspect(engine).get_table_names())
        engine.dispose()

        expected_tables = {
            "users",
            "revoked_tokens",
            "advertising_platforms",
            "campaigns",
            "campaign_performance_metrics",
            "budget_recommendations",
            "campaign_alerts",
            "alembic_version",
        }
        assert expected_tables.issubset(table_names)
    finally:
        get_settings.cache_clear()


def test_campaign_and_related_model_relationships(db_session: Session):
    platform = _create_sample_platform(db_session)
    campaign = _create_sample_campaign(db_session, platform.id)

    metric = CampaignPerformanceMetric(
        campaign_id=campaign.id,
        recorded_date=date(2026, 11, 10),
        impressions=5000,
        clicks=250,
        spend=Decimal("95.50"),
        conversions=15,
        simulated_revenue=Decimal("450.00"),
        is_simulated=True,
    )
    rec = BudgetRecommendation(
        campaign_id=campaign.id,
        current_budget=Decimal("1000.00"),
        recommended_budget=Decimal("1200.00"),
        recommendation_reason="Strong simulated ROAS above 3.0x.",
        rule_code="SCALE_HIGH_ROAS",
        status="pending",
    )
    alert = CampaignAlert(
        campaign_id=campaign.id,
        alert_type="overspend",
        alert_message="Spend pacing above daily target.",
        severity="warning",
        is_read=False,
    )
    db_session.add_all([metric, rec, alert])
    db_session.commit()
    db_session.refresh(campaign)
    db_session.refresh(platform)

    assert len(platform.campaigns) == 1
    assert campaign.platform.code == "google_ads"
    assert len(campaign.metrics) == 1
    assert campaign.metrics[0].simulated_revenue == Decimal("450.00")
    assert len(campaign.recommendations) == 1
    assert campaign.recommendations[0].rule_code == "SCALE_HIGH_ROAS"
    assert len(campaign.alerts) == 1
    assert campaign.alerts[0].severity == "warning"


def test_deleting_campaign_cascades_to_children_but_keeps_platform(db_session: Session):
    platform = _create_sample_platform(db_session)
    campaign = _create_sample_campaign(db_session, platform.id)

    db_session.add(
        CampaignPerformanceMetric(
            campaign_id=campaign.id,
            recorded_date=date(2026, 11, 12),
            impressions=1000,
            clicks=40,
            spend=Decimal("25.00"),
            conversions=2,
            simulated_revenue=Decimal("80.00"),
        )
    )
    db_session.add(
        BudgetRecommendation(
            campaign_id=campaign.id,
            current_budget=Decimal("1000.00"),
            recommended_budget=Decimal("800.00"),
            recommendation_reason="High CPA detected.",
            rule_code="CUT_HIGH_CPA",
        )
    )
    db_session.add(
        CampaignAlert(
            campaign_id=campaign.id,
            alert_type="high_cpa",
            alert_message="CPA exceeded target.",
            severity="warning",
        )
    )
    db_session.commit()

    db_session.delete(campaign)
    db_session.commit()

    assert db_session.scalar(select(func.count(Campaign.id))) == 0
    assert db_session.scalar(select(func.count(CampaignPerformanceMetric.id))) == 0
    assert db_session.scalar(select(func.count(BudgetRecommendation.id))) == 0
    assert db_session.scalar(select(func.count(CampaignAlert.id))) == 0
    assert db_session.scalar(select(func.count(AdvertisingPlatform.id))) == 1


def test_cannot_delete_platform_with_existing_campaigns(db_session: Session):
    platform = _create_sample_platform(db_session)
    _create_sample_campaign(db_session, platform.id)

    db_session.delete(platform)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_campaign_check_constraints(db_session: Session):
    platform = _create_sample_platform(db_session)
    user = _create_sample_user(db_session)

    # 1. Invalid daily_budget > total_budget
    bad_budget = Campaign(
        user_id=user.id,
        platform_id=platform.id,
        name="Invalid Budget Campaign",
        status="active",
        objective="conversions",
        total_budget=Decimal("100.00"),
        daily_budget=Decimal("150.00"),
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 10),
    )
    db_session.add(bad_budget)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # 2. Invalid end_date < start_date
    bad_dates = Campaign(
        user_id=user.id,
        platform_id=platform.id,
        name="Invalid Dates Campaign",
        status="draft",
        objective="traffic",
        total_budget=Decimal("500.00"),
        daily_budget=Decimal("50.00"),
        start_date=date(2026, 11, 20),
        end_date=date(2026, 11, 10),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # 3. Invalid status value
    bad_status = Campaign(
        user_id=user.id,
        platform_id=platform.id,
        name="Invalid Status Campaign",
        status="archived",
        objective="awareness",
        total_budget=Decimal("500.00"),
        daily_budget=Decimal("50.00"),
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 10),
    )
    db_session.add(bad_status)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_metric_constraints_and_unique_date_per_campaign(db_session: Session):
    platform = _create_sample_platform(db_session)
    campaign = _create_sample_campaign(db_session, platform.id)

    # Clicks cannot exceed impressions
    invalid_clicks = CampaignPerformanceMetric(
        campaign_id=campaign.id,
        recorded_date=date(2026, 11, 5),
        impressions=100,
        clicks=150,
        spend=Decimal("20.00"),
        conversions=1,
        simulated_revenue=Decimal("50.00"),
    )
    db_session.add(invalid_clicks)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate (campaign_id, recorded_date) must fail
    m1 = CampaignPerformanceMetric(
        campaign_id=campaign.id,
        recorded_date=date(2026, 11, 6),
        impressions=1000,
        clicks=50,
        spend=Decimal("20.00"),
        conversions=2,
        simulated_revenue=Decimal("90.00"),
    )
    m2 = CampaignPerformanceMetric(
        campaign_id=campaign.id,
        recorded_date=date(2026, 11, 6),
        impressions=1200,
        clicks=60,
        spend=Decimal("25.00"),
        conversions=3,
        simulated_revenue=Decimal("120.00"),
    )
    db_session.add(m1)
    db_session.commit()
    db_session.add(m2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_seeder_inserts_realistic_data_and_is_idempotent(db_session: Session):
    first_summary = seed_database(db_session, reference_date=date(2026, 12, 2))

    assert first_summary["users"] == 1
    assert first_summary["platforms"] == 3
    assert first_summary["campaigns"] == 12
    assert first_summary["metrics"] == 110
    assert first_summary["recommendations"] > 0
    assert first_summary["alerts"] > 0

    platform_codes = set(db_session.scalars(select(AdvertisingPlatform.code)).all())
    assert platform_codes == {"google_ads", "instagram", "youtube"}

    statuses = set(db_session.scalars(select(Campaign.status)).all())
    assert {"active", "paused", "completed", "draft"}.issubset(statuses)

    # All seeded metrics must be marked simulated
    non_simulated_count = db_session.scalar(
        select(func.count(CampaignPerformanceMetric.id)).where(
            CampaignPerformanceMetric.is_simulated.is_(False)
        )
    )
    assert non_simulated_count == 0

    # Running seeder a second time must insert zero duplicate rows
    second_summary = seed_database(db_session, reference_date=date(2026, 12, 2))
    assert second_summary == {
        "users": 0,
        "platforms": 0,
        "campaigns": 0,
        "metrics": 0,
        "recommendations": 0,
        "alerts": 0,
    }
    assert db_session.scalar(select(func.count(Campaign.id))) == 12
    assert db_session.scalar(select(func.count(CampaignPerformanceMetric.id))) == 110
