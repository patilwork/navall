#!/usr/bin/env python3
"""Post-run disk optimization for NAVAll datasets.

Safe defaults:
- dry-run by default
- never touches raw landed source artifacts
- never touches curated parquet outputs
- focuses on reclaiming intermediate staging JSONL space
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class FileStat:
    path: Path
    size_bytes: int


def _format_bytes(size: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)}{unit}"
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{size}B"


def _gather_files(root: Path, pattern: str) -> list[FileStat]:
    if not root.exists():
        return []
    files: list[FileStat] = []
    for path in root.glob(pattern):
        if path.is_file():
            files.append(FileStat(path=path, size_bytes=path.stat().st_size))
    return sorted(files, key=lambda item: item.size_bytes, reverse=True)


def _sum_bytes(items: Iterable[FileStat]) -> int:
    return sum(item.size_bytes for item in items)


def _print_section(title: str, items: list[FileStat], limit: int = 10) -> None:
    print(title)
    if not items:
        print("  none")
        return
    total = _sum_bytes(items)
    print(f"  files: {len(items)}")
    print(f"  size:  {_format_bytes(total)}")
    for item in items[:limit]:
        print(f"  - {_format_bytes(item.size_bytes):>8}  {item.path}")


def _delete_files(items: list[FileStat]) -> int:
    reclaimed = 0
    for item in items:
        item.path.unlink(missing_ok=True)
        reclaimed += item.size_bytes
    return reclaimed


def _checkpoint_summary(root: Path) -> dict[str, str] | None:
    checkpoint = root / "state" / "backfill_checkpoint.json"
    if not checkpoint.exists():
        return None
    return json.loads(checkpoint.read_text())


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize post-run NAVAll disk usage.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repo root. Defaults to the current working directory.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually delete reclaimable files. Default is dry-run.",
    )
    parser.add_argument(
        "--prune-staging",
        action="store_true",
        help="Delete all staging JSONL files except .gitkeep.",
    )
    parser.add_argument(
        "--prune-empty-staging",
        action="store_true",
        help="Delete only zero-byte staging JSONL files.",
    )
    parser.add_argument(
        "--prune-run-logs",
        action="store_true",
        help="Delete chunk runner logs under state/backfill_chunks and the runner log.",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    staging_dir = root / "data" / "staging"
    state_dir = root / "state"
    reports_dir = root / "reports"
    raw_dir = root / "data" / "raw"
    curated_dir = root / "data" / "curated"

    staging_files = _gather_files(staging_dir, "*.jsonl")
    empty_staging = [item for item in staging_files if item.size_bytes == 0]
    nonempty_staging = [item for item in staging_files if item.size_bytes > 0]
    chunk_logs = _gather_files(state_dir / "backfill_chunks", "*.log")
    runner_log_path = state_dir / "backfill_chunked_runner.log"
    runner_logs = (
        [FileStat(runner_log_path, runner_log_path.stat().st_size)]
        if runner_log_path.exists()
        else []
    )

    raw_size = sum(path.stat().st_size for path in raw_dir.rglob("*") if path.is_file())
    curated_size = sum(path.stat().st_size for path in curated_dir.rglob("*") if path.is_file())
    reports_size = sum(path.stat().st_size for path in reports_dir.rglob("*") if path.is_file())

    checkpoint = _checkpoint_summary(root)
    print("Disk Snapshot")
    print(f"  raw:     {_format_bytes(raw_size)}")
    print(f"  curated: {_format_bytes(curated_size)}")
    print(f"  staging: {_format_bytes(_sum_bytes(staging_files))}")
    print(f"  reports: {_format_bytes(reports_size)}")
    if checkpoint:
        print(
            "  checkpoint:"
            f" {checkpoint.get('last_completed_date')} ({checkpoint.get('run_id')})"
        )

    print()
    _print_section("Staging JSONL", nonempty_staging)
    print()
    _print_section("Empty staging files", empty_staging)
    print()
    _print_section("Backfill logs", chunk_logs + runner_logs)
    print()

    reclaimable: list[FileStat] = []
    if args.prune_staging:
        reclaimable.extend(nonempty_staging)
    if args.prune_empty_staging:
        reclaimable.extend(empty_staging)
    if args.prune_run_logs:
        reclaimable.extend(chunk_logs)
        reclaimable.extend(runner_logs)

    if not reclaimable:
        print("No prune targets selected. Use one or more of:")
        print("  --prune-staging")
        print("  --prune-empty-staging")
        print("  --prune-run-logs")
        print("Add --apply to actually delete files.")
        return 0

    unique: dict[Path, FileStat] = {item.path: item for item in reclaimable}
    targets = sorted(unique.values(), key=lambda item: item.size_bytes, reverse=True)

    print("Selected for removal")
    _print_section("Targets", targets)
    print()

    if not args.apply:
        print("Dry run only. Re-run with --apply to delete the selected files.")
        return 0

    reclaimed = _delete_files(targets)
    print(f"Deleted {len(targets)} file(s), reclaimed {_format_bytes(reclaimed)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
