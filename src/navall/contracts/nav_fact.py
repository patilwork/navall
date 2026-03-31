"""Canonical NAV fact contract — MASTER_PLAN.md § NAV fact contract."""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SourceTag = Literal["amfi_snapshot", "amfi_history", "mfapi_history"]


class NAVFact(BaseModel):
    """A single NAV observation for one scheme on one date."""

    scheme_code: int
    nav_date: date
    nav: str = Field(..., description="Decimal as string during parsing")
    repurchase_price: str | None = None
    sale_price: str | None = None
    source: SourceTag
    raw_file: str = Field(..., description="Relative path to landed artifact")
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    row_hash: str = Field("", description="Deterministic hash of canonical content")

    @model_validator(mode="after")
    def _compute_row_hash(self) -> NAVFact:
        if not self.row_hash:
            payload = f"{self.scheme_code}|{self.nav_date.isoformat()}|{self.nav}|{self.source}"
            self.row_hash = hashlib.sha256(payload.encode()).hexdigest()[:16]
        return self
