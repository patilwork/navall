"""Gap ledger contract — MASTER_PLAN.md § Gap ledger contract."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class GapEntry(BaseModel):
    """A single entry in the coverage gap ledger."""

    gap_id: str
    scheme_code: int | None = None
    start_date: date
    end_date: date
    reason: str
    source_attempted: str
    evidence_path: str | None = None
    status: Literal["open", "resolved", "deferred"] = "open"
    detected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
