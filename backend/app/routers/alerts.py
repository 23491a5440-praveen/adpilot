"""REST API router for rule-based Smart Alert Management."""

from fastapi import APIRouter, Body, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas.alert import (
    AlertEvaluationResponse,
    AlertItem,
    AlertListResponse,
    AlertReadUpdate,
    AlertSeverity,
)
from app.schemas.campaign import ErrorResponse
from app.services import alert_service

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get(
    "",
    response_model=AlertListResponse,
    summary="List campaign alerts",
    description=(
        "Retrieve campaign alerts stored in `campaign_alerts` with optional severity, "
        "campaign_id, and is_read filters. Runs idempotent rule evaluation by default "
        "without creating duplicates."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Invalid query parameters"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def list_alerts(
    severity: AlertSeverity | None = Query(None, description="Filter by severity: info, warning, critical."),
    campaign_id: int | None = Query(None, gt=0, description="Filter by campaign ID."),
    is_read: bool | None = Query(None, description="Filter by read/unread state."),
    evaluate: bool = Query(True, description="Evaluate rules before listing (idempotent)."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertListResponse:
    """List alerts owned by the authenticated user with optional filters."""
    return alert_service.get_alerts(
        db,
        user_id=current_user.id,
        severity=severity,
        campaign_id=campaign_id,
        is_read=is_read,
        evaluate=evaluate,
    )


@router.post(
    "/evaluate",
    response_model=AlertEvaluationResponse,
    summary="Evaluate alert rules",
    description="Run all 7 alert detection rules for the authenticated user and persist new alerts.",
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def evaluate_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertEvaluationResponse:
    """Trigger idempotent alert rule evaluation for the authenticated user."""
    return alert_service.evaluate_alerts_endpoint(db, user_id=current_user.id)


@router.patch(
    "/{alert_id}/read",
    response_model=AlertItem,
    summary="Mark alert read or unread",
    description="Update the `is_read` status of an existing alert owned by the user.",
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Alert not found"},
        422: {"model": ErrorResponse, "description": "Invalid alert ID or payload"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def update_alert_read_status(
    alert_id: int = Path(..., gt=0, description="Positive integer alert ID."),
    payload: AlertReadUpdate = Body(default_factory=AlertReadUpdate),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertItem:
    """Mark an owned alert as read or unread."""
    return alert_service.mark_alert_read(
        db, alert_id, user_id=current_user.id, is_read=payload.is_read
    )
