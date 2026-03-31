#!/usr/bin/env python3
"""Rebuild curated NAV history from landed AMFI raw files.

This is an additive repair tool for cases where chunked backfill runs landed raw
history successfully but the curated monthly Parquet partitions became
incomplete. It reconstructs the monthly partitions from:

1. the latest landed AMFI history file for each available date
2. the latest landed AMFI snapshot, only for keys not already present in history
"""

from __future__ import annotations

import argparse
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from navall.contracts.nav_fact import NAVFact
from navall.parsers.amfi import parse_amfi_text

HISTORY_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<ts>\d{8}T\d{6})\.txt$")
SNAPSHOT_RE = re.compile(r"^snapshot_(?P<ts>\d{8}T\d{6})\.txt$")


@dataclass
class RebuildStats:
    history_files_used: int = 0
    history_rows_written: int = 0
    snapshot_rows_added: int = 0
    month_partitions_written: int = 0


def _facts_to_table(facts: list[NAVFact]) -> pa.Table:
    rows = []
    for fact in facts:
        row = fact.model_dump()
        row["nav_date"] = row["nav_date"].isoformat()
        if row["ingested_at"] is not None:
            row["ingested_at"] = row["ingested_at"].isoformat()
        rows.append(row)
    if not rows:
        return pa.table({})
    return pa.Table.from_pylist(rows)


def _write_month_partition(out_dir: Path, year: int, month: int, facts: list[NAVFact]) -> Path:
    part_dir = out_dir / f"year={year}" / f"month={month:02d}"
    part_dir.mkdir(parents=True, exist_ok=True)
    path = part_dir / "data.parquet"
    pq.write_table(_facts_to_table(facts), path)
    return path


def _latest_history_files(history_dir: Path) -> dict[str, Path]:
    latest: dict[str, Path] = {}
    latest_ts: dict[str, str] = {}
    for path in history_dir.glob("*.txt"):
        match = HISTORY_RE.match(path.name)
        if match is None:
            continue
        day = match.group("date")
        ts = match.group("ts")
        if day not in latest_ts or ts > latest_ts[day]:
            latest[day] = path
            latest_ts[day] = ts
    return latest


def _latest_snapshot_file(amfi_raw_dir: Path) -> Path | None:
    latest_path: Path | None = None
    latest_ts = ""
    for path in amfi_raw_dir.glob("snapshot_*.txt"):
        match = SNAPSHOT_RE.match(path.name)
        if match is None:
            continue
        ts = match.group("ts")
        if ts > latest_ts:
            latest_path = path
            latest_ts = ts
    return latest_path


def _flush_month(
    out_dir: Path,
    month_key: str | None,
    month_facts: dict[tuple[int, str], NAVFact],
    stats: RebuildStats,
) -> None:
    if month_key is None or not month_facts:
        return
    year_str, month_str = month_key.split("-")
    _write_month_partition(out_dir, int(year_str), int(month_str), list(month_facts.values()))
    stats.month_partitions_written += 1
    stats.history_rows_written += len(month_facts)


def rebuild_nav_history(root: Path, out_dir: Path) -> RebuildStats:
    history_dir = root / "data" / "raw" / "amfi" / "history"
    amfi_raw_dir = root / "data" / "raw" / "amfi"
    latest_history = _latest_history_files(history_dir)
    if not latest_history:
        raise FileNotFoundError(f"no AMFI history files found under {history_dir}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stats = RebuildStats()
    current_month: str | None = None
    current_facts: dict[tuple[int, str], NAVFact] = {}

    for day in sorted(latest_history):
        path = latest_history[day]
        result = parse_amfi_text(path.read_text(), source="amfi_history", raw_file=str(path))
        stats.history_files_used += 1
        month_key = day[:7]
        if current_month is None:
            current_month = month_key
        if month_key != current_month:
            _flush_month(out_dir, current_month, current_facts, stats)
            current_month = month_key
            current_facts = {}

        for fact in result.nav_facts:
            key = (fact.scheme_code, fact.nav_date.isoformat())
            current_facts[key] = fact

    _flush_month(out_dir, current_month, current_facts, stats)

    snapshot_path = _latest_snapshot_file(amfi_raw_dir)
    if snapshot_path is not None:
        snapshot_result = parse_amfi_text(
            snapshot_path.read_text(),
            source="amfi_snapshot",
            raw_file=str(snapshot_path),
        )
        snapshot_by_month: dict[str, list[NAVFact]] = defaultdict(list)
        for fact in snapshot_result.nav_facts:
            snapshot_by_month[fact.nav_date.strftime("%Y-%m")].append(fact)

        for month_key, facts in snapshot_by_month.items():
            year_str, month_str = month_key.split("-")
            partition_path = out_dir / f"year={year_str}" / f"month={month_str}" / "data.parquet"
            existing: dict[tuple[int, str], NAVFact] = {}
            if partition_path.exists():
                table = pq.read_table(partition_path)
                for row in table.to_pylist():
                    existing[(int(row["scheme_code"]), str(row["nav_date"]))] = NAVFact(
                        scheme_code=int(row["scheme_code"]),
                        nav_date=row["nav_date"],
                        nav=str(row["nav"]),
                        repurchase_price=row.get("repurchase_price"),
                        sale_price=row.get("sale_price"),
                        source=str(row["source"]),
                        raw_file=str(row["raw_file"]),
                        ingested_at=row["ingested_at"],
                        row_hash=str(row["row_hash"]),
                    )
            for fact in facts:
                key = (fact.scheme_code, fact.nav_date.isoformat())
                if key not in existing:
                    existing[key] = fact
                    stats.snapshot_rows_added += 1
            _write_month_partition(out_dir, int(year_str), int(month_str), list(existing.values()))

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild curated nav_history from AMFI raw files.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repo root. Defaults to the current working directory.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output nav_history directory. Defaults to <root>/data/curated_rebuilt/nav_history.",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = args.out.resolve() if args.out else root / "data" / "curated_rebuilt" / "nav_history"
    stats = rebuild_nav_history(root, out_dir)
    print("Rebuild complete")
    print(f"  Output: {out_dir}")
    print(f"  History files used: {stats.history_files_used}")
    print(f"  History rows written: {stats.history_rows_written}")
    print(f"  Snapshot rows added: {stats.snapshot_rows_added}")
    print(f"  Partitions written: {stats.month_partitions_written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
