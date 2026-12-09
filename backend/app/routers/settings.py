"""REST API router for persistent per-user application preferences and alert thresholds."""

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.models import User
from app.schemas.campaign import ErrorResponse
from app.schemas.setting import SettingsResponse, SettingsUpdateRequest
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get(
    "",
    response_model=SettingsResponse,
    summary="Get application settings and alert thresholds",
    description="Retrieve persisted UI preferences and alert threshold values for the current user.",
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def get_settings_endpoint(
    current_user: User = Depends(get_current_user),
) -> SettingsResponse:
    """Return persisted preferences and alert thresholds for the authenticated user."""
    return settings_service.get_settings_data(user_id=current_user.id)


@router.put(
    "",
    response_model=SettingsResponse,
    summary="Update application settings and alert thresholds",
    description=(
        "Validate and persist application preferences and alert thresholds for the current user. "
        "Budget warning percentage must be lower than budget critical percentage."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def update_settings_endpoint(
    payload: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> SettingsResponse:
    """Persist validated preferences and alert thresholds for the authenticated user."""
    return settings_service.save_settings_data(payload, user_id=current_user.id)
