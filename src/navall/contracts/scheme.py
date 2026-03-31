"""Canonical scheme contract — MASTER_PLAN.md § Scheme contract."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class Scheme(BaseModel):
    """A mutual fund scheme as defined by the canonical contract."""

    scheme_code: int = Field(..., description="Unique AMFI scheme code")
    scheme_name: str = Field(..., description="Exact raw display name")
    fund_house: str = Field(..., description="AMC / fund house name")
    scheme_type: str = Field("", description="Source category family")
    scheme_category: str = Field("", description="Normalized human-readable category")
    isin_growth: str | None = Field(None, description="ISIN for growth option")
    isin_div_reinvestment: str | None = Field(
        None, description="ISIN for dividend reinvestment option"
    )
    source_first_seen_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="When this scheme was first observed",
    )
    source_last_seen_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="When this scheme was last observed",
    )
    is_active_guess: bool = Field(True, description="Best-effort active/inactive flag")
