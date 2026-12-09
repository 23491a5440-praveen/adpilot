"""Comprehensive Pytest suite for Stage 3 Campaign Management REST APIs."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    AdvertisingPlatform,
    CampaignAlert,
    CampaignPerformanceMetric,
    User,
)


@pytest.fixture()
def test_context():
    """Provide an isolated in-memory SQLite DB, FastAPI TestClient, and seeded platforms."""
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
    testing_session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    # Seed active and inactive platforms for API tests
    with testing_session_local() as db:
        google = AdvertisingPlatform(
            code="google_ads",
            name="Google Ads",
            description="Google Search & Shopping",
            is_active=True,
        )
        instagram = AdvertisingPlatform(
            code="instagram",
            name="Instagram",
            description="Instagram Feed & Reels",
            is_active=True,
        )
        youtube = AdvertisingPlatform(
            code="youtube",
            name="YouTube",
            description="YouTube Video Ads",
            is_active=True,
        )
        legacy = AdvertisingPlatform(
            code="legacy_net",
            name="Legacy Network",
            description="Inactive platform for validation tests",
            is_active=False,
        )
        db.add_all([google, instagram, youtube, legacy])
        user = User(
            full_name="Campaign Tester",
            email="campaigns.tester@adpilot.local",
            hashed_password=hash_password("StrongPass123!"),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        platforms = {
            "google_ads": google.id,
            "instagram": instagram.id,
            "youtube": youtube.id,
            "inactive": legacy.id,
        }
        token, _, _ = create_access_token(user_id=user.id, email=user.email)

    def override_get_db():
        db = testing_session_local()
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
            "session_factory": testing_session_local,
            "platforms": platforms,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _valid_payload(platform_id: int, **overrides) -> dict:
    payload = {
        "name": "Winter Search Launch",
        "platform_id": platform_id,
        "objective": "conversions",
        "status": "active",
        "total_budget": "3000.00",
        "daily_budget": "150.00",
        "start_date": "2026-12-01",
        "end_date": "2026-12-31",
    }
    payload.update(overrides)
    return payload


def test_create_campaign_success(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]

    response = client.post("/api/v1/campaigns", json=_valid_payload(google_id))
    assert response.status_code == 201

    data = response.json()
    assert data["id"] > 0
    assert data["name"] == "Winter Search Launch"
    assert data["platform_id"] == google_id
    assert data["platform"]["code"] == "google_ads"
    assert data["platform"]["name"] == "Google Ads"
    assert data["objective"] == "conversions"
    assert data["status"] == "active"
    assert Decimal(data["total_budget"]) == Decimal("3000.00")
    assert Decimal(data["daily_budget"]) == Decimal("150.00")


def test_create_campaign_missing_required_fields(test_context):
    client = test_context["client"]
    response = client.post("/api/v1/campaigns", json={"name": "Incomplete"})
    assert response.status_code == 422
    assert "detail" in response.json()


def test_create_campaign_blank_name_rejected(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]

    response = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, name="   "),
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "budget_override",
    [
        {"total_budget": "0.00", "daily_budget": "10.00"},
        {"total_budget": "-500.00", "daily_budget": "10.00"},
        {"total_budget": "500.00", "daily_budget": "0.00"},
        {"total_budget": "500.00", "daily_budget": "-25.00"},
        {"total_budget": "500.00", "daily_budget": "600.00"},
    ],
)
def test_create_campaign_invalid_budgets(test_context, budget_override):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]

    response = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, **budget_override),
    )
    assert response.status_code == 422


def test_create_campaign_invalid_date_range(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]

    response = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(
            google_id,
            start_date="2026-12-20",
            end_date="2026-12-10",
        ),
    )
    assert response.status_code == 422


def test_create_campaign_invalid_objective_or_status(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]

    bad_obj = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, objective="branding"),
    )
    assert bad_obj.status_code == 422

    bad_status = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, status="archived"),
    )
    assert bad_status.status_code == 422


def test_create_campaign_invalid_or_inactive_platform_ids(test_context):
    client = test_context["client"]
    inactive_id = test_context["platforms"]["inactive"]

    # Non-positive platform ID rejected by Pydantic
    non_positive = client.post("/api/v1/campaigns", json=_valid_payload(0))
    assert non_positive.status_code == 422

    # Nonexistent platform ID returns 404
    missing = client.post("/api/v1/campaigns", json=_valid_payload(99999))
    assert missing.status_code == 404
    assert "not found" in missing.json()["detail"].lower()

    # Inactive platform ID returns 422
    inactive = client.post("/api/v1/campaigns", json=_valid_payload(inactive_id))
    assert inactive.status_code == 422
    assert "inactive" in inactive.json()["detail"].lower()


def test_list_campaigns_pagination_filters_and_search(test_context):
    client = test_context["client"]
    p = test_context["platforms"]

    samples = [
        _valid_payload(p["google_ads"], name="Google Search Alpha", status="active"),
        _valid_payload(p["google_ads"], name="Google Display Beta", status="paused"),
        _valid_payload(p["instagram"], name="Instagram Reels Launch", status="active"),
        _valid_payload(p["youtube"], name="YouTube Video Promo", status="completed"),
        _valid_payload(p["youtube"], name="YouTube Draft Idea", status="draft"),
    ]
    for item in samples:
        res = client.post("/api/v1/campaigns", json=item)
        assert res.status_code == 201

    # 1. Full list with pagination metadata
    page1 = client.get("/api/v1/campaigns?page=1&page_size=2")
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 2
    assert body1["pagination"] == {
        "total": 5,
        "page": 1,
        "page_size": 2,
        "total_pages": 3,
        "has_next": True,
        "has_prev": False,
    }

    page3 = client.get("/api/v1/campaigns?page=3&page_size=2")
    assert page3.status_code == 200
    body3 = page3.json()
    assert len(body3["items"]) == 1
    assert body3["pagination"]["has_next"] is False
    assert body3["pagination"]["has_prev"] is True

    # 2. Platform filtering (by platform code and by platform_id)
    by_code = client.get("/api/v1/campaigns?platform=youtube")
    assert by_code.status_code == 200
    assert by_code.json()["pagination"]["total"] == 2

    by_id = client.get(f"/api/v1/campaigns?platform_id={p['instagram']}")
    assert by_id.status_code == 200
    assert by_id.json()["pagination"]["total"] == 1
    assert by_id.json()["items"][0]["name"] == "Instagram Reels Launch"

    # 3. Status filtering
    by_status = client.get("/api/v1/campaigns?status=active")
    assert by_status.status_code == 200
    assert by_status.json()["pagination"]["total"] == 2
    assert all(item["status"] == "active" for item in by_status.json()["items"])

    # 4. Search by name (case-insensitive)
    by_search = client.get("/api/v1/campaigns?search=reels")
    assert by_search.status_code == 200
    assert by_search.json()["pagination"]["total"] == 1
    assert by_search.json()["items"][0]["name"] == "Instagram Reels Launch"


def test_get_single_campaign_success_and_not_found(test_context):
    client = test_context["client"]
    instagram_id = test_context["platforms"]["instagram"]

    created = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(instagram_id, name="IG Holiday Push"),
    ).json()

    fetched = client.get(f"/api/v1/campaigns/{created['id']}")
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["id"] == created["id"]
    assert data["platform"]["code"] == "instagram"
    assert data["platform"]["name"] == "Instagram"

    missing = client.get("/api/v1/campaigns/99999")
    assert missing.status_code == 404

    invalid_id = client.get("/api/v1/campaigns/0")
    assert invalid_id.status_code == 422


def test_update_campaign_success_validation_and_not_found(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]
    youtube_id = test_context["platforms"]["youtube"]

    created = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, total_budget="1000.00", daily_budget="100.00"),
    ).json()
    cid = created["id"]

    # Valid update (name, platform, status, budgets)
    updated = client.put(
        f"/api/v1/campaigns/{cid}",
        json={
            "name": "Updated YouTube Campaign",
            "platform_id": youtube_id,
            "status": "paused",
            "total_budget": "1500.00",
            "daily_budget": "200.00",
        },
    )
    assert updated.status_code == 200
    updated_data = updated.json()
    assert updated_data["name"] == "Updated YouTube Campaign"
    assert updated_data["platform"]["code"] == "youtube"
    assert updated_data["status"] == "paused"
    assert Decimal(updated_data["total_budget"]) == Decimal("1500.00")

    # Cross-field validation on partial update: daily_budget (200) > new total_budget (150)
    bad_partial = client.put(
        f"/api/v1/campaigns/{cid}",
        json={"total_budget": "150.00"},
    )
    assert bad_partial.status_code == 422

    # Empty update body rejected
    empty_put = client.put(f"/api/v1/campaigns/{cid}", json={})
    assert empty_put.status_code == 422

    # Updating nonexistent campaign returns 404
    missing = client.put(
        "/api/v1/campaigns/99999",
        json={"status": "paused"},
    )
    assert missing.status_code == 404


def test_delete_campaign_success_cascades_and_not_found(test_context):
    client = test_context["client"]
    google_id = test_context["platforms"]["google_ads"]
    session_factory = test_context["session_factory"]

    created = client.post(
        "/api/v1/campaigns",
        json=_valid_payload(google_id, name="Campaign To Delete"),
    ).json()
    cid = created["id"]

    # Attach child metric and alert to verify cascade deletion works via API delete
    with session_factory() as db:
        db.add(
            CampaignPerformanceMetric(
                campaign_id=cid,
                recorded_date=date(2026, 12, 2),
                impressions=1000,
                clicks=50,
                spend=Decimal("40.00"),
                conversions=3,
                simulated_revenue=Decimal("150.00"),
                is_simulated=True,
            )
        )
        db.add(
            CampaignAlert(
                campaign_id=cid,
                alert_type="overspend",
                alert_message="Test cascade alert",
                severity="info",
            )
        )
        db.commit()

    deleted = client.delete(f"/api/v1/campaigns/{cid}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    # Verify campaign and children are gone
    after_get = client.get(f"/api/v1/campaigns/{cid}")
    assert after_get.status_code == 404

    with session_factory() as db:
        assert db.scalar(select(func.count(CampaignPerformanceMetric.id))) == 0
        assert db.scalar(select(func.count(CampaignAlert.id))) == 0

    # Deleting nonexistent campaign returns 404
    missing_delete = client.delete("/api/v1/campaigns/99999")
    assert missing_delete.status_code == 404


def test_swagger_docs_and_openapi_schema_available(test_context):
    client = test_context["client"]

    docs_response = client.get("/docs")
    assert docs_response.status_code == 200

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    paths = openapi_response.json()["paths"]
    assert "/api/v1/campaigns" in paths
    assert "/api/v1/campaigns/{campaign_id}" in paths
