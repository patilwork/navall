"""Fetch manifest contract — MASTER_PLAN.md § Fetch manifest contract."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class FetchManifestEntry(BaseModel):
    """One row in the fetch manifest, tracking a single HTTP request."""

    run_id: str
    source: str
    request_url: str
    requested_for: str = Field("", description="Logical target, e.g. a date or scheme code")
    http_status: int | None = None
    content_type: str | None = None
    sha256: str | None = None
    saved_path: str | None = None
    parse_status: Literal["ok", "skipped", "error", "html_fallback"] | None = None
    row_count: int | None = None
    error: str | None = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
