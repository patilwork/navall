"""Validation checks for NAVAll data quality."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pyarrow.parquet as pq

from navall import config


@dataclass
class ValidationResult:
    """Aggregated result of all validation checks."""

    checks_run: int = 0
    checks_passed: int = 0
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.issues) == 0


def check_schemes_parquet(root: Path | None = None) -> ValidationResult:
    """Validate that schemes.parquet exists and has expected columns."""
    result = ValidationResult()
    path = config.schemes_parquet(root)

    result.checks_run += 1
    if not path.exists():
        result.issues.append(f"schemes.parquet not found at {path}")
        return result
    result.checks_passed += 1

    table = pq.read_table(path)

    result.checks_run += 1
    expected_cols = {"scheme_code", "scheme_name", "fund_house"}
    actual_cols = set(table.column_names)
    missing = expected_cols - actual_cols
    if missing:
        result.issues.append(f"schemes.parquet missing columns: {missing}")
    else:
        result.checks_passed += 1

    result.checks_run += 1
    if table.num_rows == 0:
        result.issues.append("schemes.parquet has 0 rows")
    else:
        result.checks_passed += 1

    # Check for duplicate scheme codes
    result.checks_run += 1
    codes = table.column("scheme_code").to_pylist()
    dupes = [code for code, count in Counter(codes).items() if count > 1]
    if dupes:
        result.issues.append(f"schemes.parquet has {len(dupes)} duplicate scheme code(s)")
    else:
        result.checks_passed += 1

    return result


def check_nav_history(root: Path | None = None) -> ValidationResult:
    """Validate the nav_history partitioned Parquet directory."""
    result = ValidationResult()
    nav_dir = config.nav_history_dir(root)

    result.checks_run += 1
    if not nav_dir.exists():
        result.issues.append(f"nav_history directory not found at {nav_dir}")
        return result
    result.checks_passed += 1

    parquet_files = list(nav_dir.rglob("*.parquet"))

    result.checks_run += 1
    if not parquet_files:
        result.issues.append("nav_history directory has no parquet files")
        return result
    result.checks_passed += 1

    # Check each partition file has expected columns
    expected_cols = {"scheme_code", "nav_date", "nav", "source", "row_hash"}
    total_rows = 0

    for pf in parquet_files:
        result.checks_run += 1
        table = pq.read_table(pf)
        actual = set(table.column_names)
        missing = expected_cols - actual
        if missing:
            result.issues.append(f"{pf.name} missing columns: {missing}")
        else:
            result.checks_passed += 1
        total_rows += table.num_rows

    # Check for duplicate (scheme_code, nav_date) across all partitions
    result.checks_run += 1
    all_keys: list[tuple[int, str]] = []
    for pf in parquet_files:
        table = pq.read_table(pf, columns=["scheme_code", "nav_date"])
        codes = table.column("scheme_code").to_pylist()
        dates = table.column("nav_date").to_pylist()
        all_keys.extend(zip(codes, dates, strict=True))

    dupe_count = len(all_keys) - len(set(all_keys))
    if dupe_count > 0:
        result.issues.append(
            f"nav_history has {dupe_count} duplicate (scheme_code, nav_date) key(s)"
        )
    else:
        result.checks_passed += 1

    return result


def run_all_checks(root: Path | None = None) -> ValidationResult:
    """Run all validation checks and return a combined result."""
    combined = ValidationResult()

    for check_fn in [check_schemes_parquet, check_nav_history]:
        sub = check_fn(root)
        combined.checks_run += sub.checks_run
        combined.checks_passed += sub.checks_passed
        combined.issues.extend(sub.issues)

    return combined
