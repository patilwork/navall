"""Unit tests for validation checks."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from navall import config
from navall.validation.checks import (
    check_nav_history,
    check_schemes_parquet,
    run_all_checks,
)


def _write_valid_schemes(root: Path) -> None:
    """Helper: write a valid schemes.parquet for testing."""
    table = pa.table({
        "scheme_code": [100, 200],
        "scheme_name": ["Fund A", "Fund B"],
        "fund_house": ["AMC X", "AMC Y"],
    })
    path = config.schemes_parquet(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)


def _write_valid_nav_history(root: Path) -> None:
    """Helper: write valid nav_history partitions."""
    table = pa.table({
        "scheme_code": [100, 200],
        "nav_date": ["2024-06-15", "2024-06-15"],
        "nav": ["50.00", "10.00"],
        "source": ["amfi_snapshot", "amfi_snapshot"],
        "row_hash": ["abc123", "def456"],
    })
    part_dir = config.nav_history_dir(root) / "year=2024" / "month=06"
    part_dir.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, part_dir / "data.parquet")


class TestSchemesValidation:
    def test_missing_file(self, tmp_path: Path) -> None:
        result = check_schemes_parquet(tmp_path)
        assert not result.ok
        assert any("not found" in i for i in result.issues)

    def test_valid_file(self, tmp_path: Path) -> None:
        _write_valid_schemes(tmp_path)
        result = check_schemes_parquet(tmp_path)
        assert result.ok

    def test_duplicate_scheme_codes(self, tmp_path: Path) -> None:
        table = pa.table({
            "scheme_code": [100, 100],
            "scheme_name": ["Fund A", "Fund A Copy"],
            "fund_house": ["AMC X", "AMC X"],
        })
        path = config.schemes_parquet(tmp_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, path)
        result = check_schemes_parquet(tmp_path)
        assert not result.ok
        assert any("duplicate" in i for i in result.issues)


class TestNAVHistoryValidation:
    def test_missing_dir(self, tmp_path: Path) -> None:
        result = check_nav_history(tmp_path)
        assert not result.ok

    def test_valid_dir(self, tmp_path: Path) -> None:
        _write_valid_nav_history(tmp_path)
        result = check_nav_history(tmp_path)
        assert result.ok

    def test_duplicate_keys(self, tmp_path: Path) -> None:
        table = pa.table({
            "scheme_code": [100, 100],
            "nav_date": ["2024-06-15", "2024-06-15"],
            "nav": ["50.00", "50.01"],
            "source": ["amfi_snapshot", "amfi_history"],
            "row_hash": ["abc", "def"],
        })
        part_dir = config.nav_history_dir(tmp_path) / "year=2024" / "month=06"
        part_dir.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, part_dir / "data.parquet")
        result = check_nav_history(tmp_path)
        assert not result.ok
        assert any("duplicate" in i for i in result.issues)


class TestRunAllChecks:
    def test_all_valid(self, tmp_path: Path) -> None:
        _write_valid_schemes(tmp_path)
        _write_valid_nav_history(tmp_path)
        result = run_all_checks(tmp_path)
        assert result.ok

    def test_empty_root(self, tmp_path: Path) -> None:
        result = run_all_checks(tmp_path)
        assert not result.ok
