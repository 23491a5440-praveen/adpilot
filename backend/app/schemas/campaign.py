"""Pydantic schemas and validation rules for Campaign Management APIs."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CampaignStatus = Literal["draft", "active", "paused", "completed"]
CampaignObjective = Literal["awareness", "traffic", "conversions"]


class PlatformSummary(BaseModel):
    """Advertising platform summary embedded in campaign responses."""

    id: int
    code: str
    name: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class CampaignBase(BaseModel):
    """Shared validated fields for campaign creation and updates."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Campaign display name (1-150 non-whitespace characters).",
        examples=["Q4 Search - SaaS Growth"],
    )
    platform_id: int = Field(
        ...,
        gt=0,
        description="ID of an active advertising platform.",
        examples=[1],
    )
    objective: CampaignObjective = Field(
        ...,
        description="Primary campaign goal: awareness, traffic, or conversions.",
        examples=["conversions"],
    )
    status: CampaignStatus = Field(
        default="draft",
        description="Campaign lifecycle status: draft, active, paused, or completed.",
        examples=["active"],
    )
    total_budget: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Total allocated campaign budget (must be greater than 0).",
        examples=["5000.00"],
    )
    daily_budget: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Maximum daily spend budget (must be > 0 and <= total_budget).",
        examples=["250.00"],
    )
    start_date: date = Field(
        ...,
        description="Campaign start date (YYYY-MM-DD).",
        examples=["2026-12-01"],
    )
    end_date: date = Field(
        ...,
        description="Campaign end date (YYYY-MM-DD, must not be earlier than start_date).",
        examples=["2026-12-31"],
    )

    @field_validator("name")
    @classmethod
    def validate_non_empty_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Campaign name must not be empty or whitespace only.")
        return cleaned

    @model_validator(mode="after")
    def validate_cross_field_rules(self) -> "CampaignBase":
        if self.daily_budget > self.total_budget:
            raise ValueError("Daily budget must not exceed total budget.")
        if self.end_date < self.start_date:
            raise ValueError("End date must not be earlier than start date.")
        return self


class CampaignCreate(CampaignBase):
    """Request payload for creating a new advertising campaign."""


class CampaignUpdate(BaseModel):
    """Request payload for updating an existing advertising campaign."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Updated campaign name.",
    )
    platform_id: int | None = Field(
        default=None,
        gt=0,
        description="Updated advertising platform ID.",
    )
    objective: CampaignObjective | None = Field(
        default=None,
        description="Updated campaign objective (awareness, traffic, conversions).",
    )
    status: CampaignStatus | None = Field(
        default=None,
        description="Updated campaign status (draft, active, paused, completed).",
    )
    total_budget: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Updated total budget (must be greater than 0).",
    )
    daily_budget: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Updated daily budget (must be greater than 0).",
    )
    start_date: date | None = Field(
        default=None,
        description="Updated start date (YYYY-MM-DD).",
    )
    end_date: date | None = Field(
        default=None,
        description="Updated end date (YYYY-MM-DD).",
    )

    @field_validator("name")
    @classmethod
    def validate_non_empty_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Campaign name must not be empty or whitespace only.")
        return cleaned

    @model_validator(mode="after")
    def validate_at_least_one_field_and_pairs(self) -> "CampaignUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided to update a campaign.")
        if (
            self.daily_budget is not None
            and self.total_budget is not None
            and self.daily_budget > self.total_budget
        ):
            raise ValueError("Daily budget must not exceed total budget.")
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("End date must not be earlier than start date.")
        return self


class CampaignResponse(BaseModel):
    """Response payload representing a single advertising campaign."""

    id: int
    name: str
    platform_id: int
    platform: PlatformSummary
    objective: CampaignObjective
    status: CampaignStatus
    total_budget: Decimal
    daily_budget: Decimal
    start_date: date
    end_date: date
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginationMeta(BaseModel):
    """Pagination metadata returned with list endpoints."""

    total: int = Field(..., description="Total number of matching records.")
    page: int = Field(..., description="Current 1-based page number.")
    page_size: int = Field(..., description="Maximum number of items per page.")
    total_pages: int = Field(..., description="Total number of available pages.")
    has_next: bool = Field(..., description="Whether a next page exists.")
    has_prev: bool = Field(..., description="Whether a previous page exists.")


class CampaignListResponse(BaseModel):
    """Paginated list of campaigns."""

    items: list[CampaignResponse]
    pagination: PaginationMeta


class ErrorResponse(BaseModel):
    """Standard JSON error payload."""

    detail: str
