"""Gap ledger generation and reporting."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from pathlib import Path

from navall import config
from navall.contracts.gap_ledger import GapEntry


def generate_pre2006_gap() -> GapEntry:
    """Generate the standard pre-2006 coverage gap entry."""
    return GapEntry(
        gap_id=f"gap-pre2006-{uuid.uuid4().hex[:8]}",
        scheme_code=None,
        start_date=date(1993, 1, 1),  # earliest Indian MF inception
        end_date=date(2006, 12, 14),
        reason="AMFI history endpoint returns HTML before 2006-12-15",
        source_attempted="amfi_history",
        status="open",
    )


def generate_gaps_from_backfill(
    manifest_entries: list[dict[str, object]],
) -> list[GapEntry]:
    """Generate gap entries from backfill manifest entries that failed or returned HTML."""
    gaps: list[GapEntry] = []
    for entry in manifest_entries:
        parse_status = entry.get("parse_status")
        if parse_status in ("html_fallback", "error"):
            requested_for = str(entry.get("requested_for", ""))
            try:
                gap_date = date.fromisoformat(requested_for)
            except ValueError:
                continue
            gaps.append(
                GapEntry(
                    gap_id=f"gap-{gap_date.isoformat()}-{uuid.uuid4().hex[:6]}",
                    scheme_code=None,
                    start_date=gap_date,
                    end_date=gap_date,
                    reason=f"backfill returned {parse_status}",
                    source_attempted="amfi_history",
                    evidence_path=str(entry.get("saved_path", "")),
                    status="open",
                )
            )
    return gaps


def write_gap_report(
    gaps: list[GapEntry],
    root: Path | None = None,
) -> Path:
    """Write the gap ledger as JSON to reports/gaps/latest.json."""
    dest = config.gaps_report(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "generated_at": datetime.now().isoformat(),
        "total_gaps": len(gaps),
        "gaps": [g.model_dump(mode="json") for g in gaps],
    }
    dest.write_text(json.dumps(data, indent=2, default=str))
    return dest


def read_gap_report(root: Path | None = None) -> dict[str, object] | None:
    """Read the latest gap report. Returns None if not found."""
    path = config.gaps_report(root)
    if not path.exists():
        return None
    return json.loads(path.read_text())  # type: ignore[no-any-return]
