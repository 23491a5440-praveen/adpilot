"""Pydantic v2 schemas for Application Settings and Advertising Platform management."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

CurrencyCode = Literal["INR", "USD", "EUR", "GBP"]
DateFormatOption = Literal["YYYY-MM-DD", "DD/MM/YYYY", "MM/DD/YYYY"]
DefaultDateRangeOption = Literal["all", "last_7_days", "last_30_days"]


class AppPreferences(BaseModel):
    """Display and notification preferences (currency is display-only)."""

    currency: CurrencyCode = "INR"
    date_format: DateFormatOption = "YYYY-MM-DD"
    default_date_range: DefaultDateRangeOption = "all"
    notifications_enabled: bool = True
    email_digest_enabled: bool = False


class AlertThresholds(BaseModel):
    """Validated thresholds used by the rule-based alert engine."""

    budget_warning_pct: Decimal = Field(default=Decimal("85.00"), gt=Decimal("0"), le=Decimal("150"))
    budget_critical_pct: Decimal = Field(default=Decimal("100.00"), gt=Decimal("0"), le=Decimal("200"))
    low_ctr_threshold: Decimal = Field(default=Decimal("1.00"), ge=Decimal("0"), le=Decimal("100"))
    high_cpa_threshold: Decimal = Field(default=Decimal("55.00"), gt=Decimal("0"))
    high_spend_threshold: Decimal = Field(default=Decimal("200.00"), gt=Decimal("0"))

    @model_validator(mode="after")
    def validate_warning_below_critical(self) -> "AlertThresholds":
        if self.budget_warning_pct >= self.budget_critical_pct:
            raise ValueError(
                "Budget warning threshold must be lower than budget critical threshold."
            )
        return self


class SettingsUpdateRequest(BaseModel):
    """Payload to update application preferences and alert thresholds."""

    preferences: AppPreferences
    thresholds: AlertThresholds


class SettingsResponse(BaseModel):
    """Persisted application settings response."""

    preferences: AppPreferences
    thresholds: AlertThresholds
    persistence_mode: str
    persistence_note: str
    updated_at: datetime


class PlatformManagementItem(BaseModel):
    """Advertising platform record with campaign reference count."""

    id: int
    code: str
    name: str
    description: str | None = None
    is_active: bool
    campaign_count: int


class PlatformListResponse(BaseModel):
    """List of advertising platforms stored in the database."""

    platforms: list[PlatformManagementItem]
    total: int


class PlatformStatusUpdate(BaseModel):
    """Payload to toggle platform active availability."""

    is_active: bool
