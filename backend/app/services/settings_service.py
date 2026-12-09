"""Persistent local JSON settings store scoped per authenticated user."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from app.schemas.setting import (
    AlertThresholds,
    AppPreferences,
    SettingsResponse,
    SettingsUpdateRequest,
)

DEFAULT_SETTINGS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "app_settings.json"
)
PERSISTENCE_NOTE = (
    "Settings are stored persistently per user in a local JSON configuration file on the "
    "backend (no database schema changes required). Currency preference affects display "
    "formatting only and does not convert stored numeric values."
)


def _resolve_settings_path() -> Path:
    override = os.environ.get("ADPILOT_SETTINGS_FILE")
    return Path(override) if override else DEFAULT_SETTINGS_PATH


def _default_response() -> SettingsResponse:
    return SettingsResponse(
        preferences=AppPreferences(),
        thresholds=AlertThresholds(),
        persistence_mode="local_json_file",
        persistence_note=PERSISTENCE_NOTE,
        updated_at=datetime.now(timezone.utc),
    )


def _read_all_raw(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def get_settings_data(user_id: int | None = None) -> SettingsResponse:
    """Load persisted settings for user_id or return defaults when not yet saved."""
    path = _resolve_settings_path()
    all_data = _read_all_raw(path)
    if not all_data:
        return _default_response()

    key = f"user_{user_id}" if user_id is not None else "default"
    users_map = all_data.get("users", {})
    raw = users_map.get(key) if isinstance(users_map, dict) else None
    if not raw and user_id is None and ("preferences" in all_data or "thresholds" in all_data):
        raw = all_data
    if not isinstance(raw, dict):
        return _default_response()

    try:
        return SettingsResponse(
            preferences=AppPreferences(**raw.get("preferences", {})),
            thresholds=AlertThresholds(**raw.get("thresholds", {})),
            persistence_mode="local_json_file",
            persistence_note=PERSISTENCE_NOTE,
            updated_at=datetime.fromisoformat(raw["updated_at"])
            if raw.get("updated_at")
            else datetime.now(timezone.utc),
        )
    except Exception:
        return _default_response()


def save_settings_data(
    payload: SettingsUpdateRequest,
    *,
    user_id: int | None = None,
) -> SettingsResponse:
    """Validate and persist updated preferences and alert thresholds for user_id."""
    path = _resolve_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    all_data = _read_all_raw(path)
    users_map = all_data.get("users")
    if not isinstance(users_map, dict):
        users_map = {}

    now = datetime.now(timezone.utc)
    key = f"user_{user_id}" if user_id is not None else "default"
    users_map[key] = {
        "preferences": payload.preferences.model_dump(mode="json"),
        "thresholds": payload.thresholds.model_dump(mode="json"),
        "updated_at": now.isoformat(),
    }
    all_data["users"] = users_map
    path.write_text(json.dumps(all_data, indent=2), encoding="utf-8")

    return SettingsResponse(
        preferences=payload.preferences,
        thresholds=payload.thresholds,
        persistence_mode="local_json_file",
        persistence_note=PERSISTENCE_NOTE,
        updated_at=now,
    )
