"""Unit tests for gap ledger and reporting."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from navall.reporting.gaps import (
    generate_gaps_from_backfill,
    generate_pre2006_gap,
    read_gap_report,
    write_gap_report,
)


class TestGapGeneration:
    def test_pre2006_gap(self) -> None:
        gap = generate_pre2006_gap()
        assert gap.start_date == date(1993, 1, 1)
        assert gap.end_date == date(2006, 12, 14)
        assert gap.status == "open"
        assert "HTML" in gap.reason or "html" in gap.reason.lower() or "2006" in gap.reason

    def test_gaps_from_backfill(self) -> None:
        entries = [
            {"requested_for": "2024-01-01", "parse_status": "ok", "saved_path": "a.txt"},
            {
                "requested_for": "2024-01-02",
                "parse_status": "html_fallback",
                "saved_path": "b.txt",
            },
            {"requested_for": "2024-01-03", "parse_status": "error", "saved_path": "c.txt"},
        ]
        gaps = generate_gaps_from_backfill(entries)
        assert len(gaps) == 2
        assert gaps[0].start_date == date(2024, 1, 2)
        assert gaps[1].start_date == date(2024, 1, 3)
        assert all(g.status == "open" for g in gaps)

    def test_gaps_from_ok_entries(self) -> None:
        entries = [
            {"requested_for": "2024-01-01", "parse_status": "ok"},
            {"requested_for": "2024-01-02", "parse_status": "ok"},
        ]
        gaps = generate_gaps_from_backfill(entries)
        assert gaps == []


class TestGapReport:
    def test_write_and_read(self, tmp_path: Path) -> None:
        gaps = [generate_pre2006_gap()]
        path = write_gap_report(gaps, root=tmp_path)
        assert path.exists()

        data = read_gap_report(tmp_path)
        assert data is not None
        assert data["total_gaps"] == 1
        assert len(data["gaps"]) == 1

    def test_read_nonexistent(self, tmp_path: Path) -> None:
        assert read_gap_report(tmp_path) is None

    def test_report_json_valid(self, tmp_path: Path) -> None:
        gaps = [generate_pre2006_gap()]
        path = write_gap_report(gaps, root=tmp_path)
        # Must be valid JSON
        data = json.loads(path.read_text())
        assert "generated_at" in data
        assert isinstance(data["gaps"], list)
