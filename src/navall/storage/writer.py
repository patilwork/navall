"""Storage writers for staging (JSONL) and curated (Parquet) outputs."""

from __future__ import annotations

import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from navall import config
from navall.contracts.nav_fact import NAVFact
from navall.contracts.scheme import Scheme

# ---------------------------------------------------------------------------
# Staging — JSONL intermediates
# ---------------------------------------------------------------------------


def write_staging_jsonl(
    nav_facts: list[NAVFact],
    label: str,
    root: Path | None = None,
) -> Path:
    """Write NAV facts as JSONL to the staging directory. Returns the output path."""
    dest = config.staging_dir(root) / f"{label}.jsonl"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w") as f:
        for nf in nav_facts:
            f.write(nf.model_dump_json() + "\n")
    return dest


# ---------------------------------------------------------------------------
# Curated — Parquet outputs
# ---------------------------------------------------------------------------


def _schemes_to_table(schemes: list[Scheme]) -> pa.Table:
    """Convert a list of Scheme models to a PyArrow table."""
    rows = [s.model_dump() for s in schemes]
    if not rows:
        return pa.table({})
    # Convert datetimes to strings for clean Parquet serialization
    for row in rows:
        for k in ("source_first_seen_at", "source_last_seen_at"):
            if row[k] is not None:
                row[k] = row[k].isoformat()
    return pa.Table.from_pylist(rows)


def write_schemes_parquet(
    schemes: list[Scheme],
    root: Path | None = None,
) -> Path:
    """Write the scheme master to curated/schemes.parquet. Returns the output path."""
    dest = config.schemes_parquet(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    table = _schemes_to_table(schemes)
    pq.write_table(table, dest)
    return dest


def _nav_facts_to_table(facts: list[NAVFact]) -> pa.Table:
    """Convert a list of NAVFact models to a PyArrow table."""
    rows = [f.model_dump() for f in facts]
    if not rows:
        return pa.table({})
    for row in rows:
        # Serialize date and datetime fields to strings for Parquet
        row["nav_date"] = row["nav_date"].isoformat()
        if row["ingested_at"] is not None:
            row["ingested_at"] = row["ingested_at"].isoformat()
    return pa.Table.from_pylist(rows)


def write_nav_history_parquet(
    facts: list[NAVFact],
    root: Path | None = None,
) -> list[Path]:
    """Write NAV facts to curated/nav_history/ partitioned by year/month.

    Returns a list of written file paths.
    """
    if not facts:
        return []

    # Group by (year, month)
    partitions: dict[tuple[int, int], list[NAVFact]] = {}
    for f in facts:
        key = (f.nav_date.year, f.nav_date.month)
        partitions.setdefault(key, []).append(f)

    written: list[Path] = []
    base = config.nav_history_dir(root)

    for (year, month), partition_facts in sorted(partitions.items()):
        part_dir = base / f"year={year}" / f"month={month:02d}"
        part_dir.mkdir(parents=True, exist_ok=True)
        dest = part_dir / "data.parquet"

        # Merge with existing partition data to avoid overwriting on chunk boundaries
        new_by_key: dict[tuple[int, str], NAVFact] = {}
        for f in partition_facts:
            new_by_key[(f.scheme_code, f.nav_date.isoformat())] = f

        if dest.exists():
            existing_table = pq.read_table(dest)
            for row in existing_table.to_pylist():
                key = (int(row["scheme_code"]), str(row["nav_date"]))
                if key not in new_by_key:
                    new_by_key[key] = NAVFact(
                        scheme_code=int(row["scheme_code"]),
                        nav_date=row["nav_date"],
                        nav=str(row["nav"]),
                        repurchase_price=row.get("repurchase_price"),
                        sale_price=row.get("sale_price"),
                        source=str(row["source"]),
                        raw_file=str(row["raw_file"]),
                        ingested_at=row.get("ingested_at"),
                        row_hash=str(row["row_hash"]),
                    )

        table = _nav_facts_to_table(list(new_by_key.values()))
        pq.write_table(table, dest)
        written.append(dest)

    return written


# ---------------------------------------------------------------------------
# Manifest / state writers
# ---------------------------------------------------------------------------


def write_run_manifest(
    entries: list[dict[str, object]],
    run_id: str,
    root: Path | None = None,
) -> Path:
    """Write a run manifest JSON file. Returns the output path."""
    dest = config.reports_dir(root) / "runs" / f"{run_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w") as f:
        json.dump(entries, f, indent=2, default=str)
    return dest
