"""Pydantic v2 schemas for Smart Alert Management APIs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

AlertSeverity = Literal["info", "warning", "critical"]


class AlertItem(BaseModel):
    """Alert response item enriched with campaign and platform metadata."""

    id: int
    campaign_id: int
    campaign_name: str
    platform_id: int
    platform_name: str
    alert_type: str
    title: str
    description: str
    severity: AlertSeverity
    is_read: bool
    created_at: datetime


class AlertListResponse(BaseModel):
    """List of campaign alerts with summary counts."""

    alerts: list[AlertItem]
    total: int
    unread_count: int
    includes_simulated_data: bool
    data_source_note: str


class AlertEvaluationResponse(BaseModel):
    """Result of running rule-based alert evaluation."""

    created_count: int
    total_alerts: int
    alerts: list[AlertItem]


class AlertReadUpdate(BaseModel):
    """Payload to mark an alert as read or unread."""

    is_read: bool = True
