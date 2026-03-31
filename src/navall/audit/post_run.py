"""Standalone post-run audit for curated NAV outputs.

This module is intentionally additive: it does not change the existing NAVAll
CLI surface. Run it with:

    uv run python -m navall.audit.post_run --sample 25
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from navall import config
from navall.parsers.amfi import parse_amfi_text
from navall.sources.mfapi import MFAPIClient

NAV_COLUMNS = ["scheme_code", "nav_date", "nav", "source", "raw_file", "row_hash"]
SCHEME_COLUMNS = ["scheme_code", "scheme_name", "fund_house"]


@dataclass
class AuditCheck:
    """One verification result for a sampled NAV fact."""

    status: str
    observed_nav: str | None = None
    detail: str | None = None


@dataclass
class AuditSample:
    """A sampled curated NAV fact and its verification results."""

    scheme_code: int
    scheme_name: str
    fund_house: str
    nav_date: str
    nav: str
    source: str
    raw_file: str
    row_hash: str
    amfi_check: AuditCheck
    mfapi_check: AuditCheck


@dataclass
class AuditReport:
    """Structured post-run audit report."""

    generated_at: str
    sample_size_requested: int
    sample_size_selected: int
    eligible_rows: int
    scheme_code_filter: int | None
    seed: int
    inventory: dict[str, Any]
    assessment: dict[str, Any]
    samples: list[AuditSample]


def _date_to_iso(value: object) -> str:
    if hasattr(value, "isoformat"):
        return str(value.isoformat())  # type: ignore[no-any-return]
    return str(value)


def _path_for_raw(raw_file: str, root: Path) -> Path:
    path = Path(raw_file)
    if path.is_absolute():
        return path
    return root / raw_file


def _navs_match(left: str, right: str) -> bool:
    try:
        return Decimal(left) == Decimal(right)
    except InvalidOperation:
        return left.strip() == right.strip()


def _load_scheme_lookup(root: Path) -> tuple[int, int, dict[int, tuple[str, str]]]:
    path = config.schemes_parquet(root)
    if not path.exists():
        raise FileNotFoundError(f"schemes.parquet not found at {path}")

    table = pq.read_table(path, columns=SCHEME_COLUMNS)
    codes = [int(code) for code in table.column("scheme_code").to_pylist()]
    names = [str(name) for name in table.column("scheme_name").to_pylist()]
    houses = [str(house) for house in table.column("fund_house").to_pylist()]

    lookup = {
        code: (name, house)
        for code, name, house in zip(codes, names, houses, strict=True)
    }
    return table.num_rows, len(set(codes)), lookup


def _build_inventory_and_sample(
    root: Path,
    sample_size: int,
    seed: int,
    scheme_code: int | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
    nav_dir = config.nav_history_dir(root)
    if not nav_dir.exists():
        raise FileNotFoundError(f"nav_history directory not found at {nav_dir}")

    parquet_files = sorted(nav_dir.rglob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"no parquet files found under {nav_dir}")

    scheme_rows, unique_scheme_codes, _ = _load_scheme_lookup(root)

    rng = random.Random(seed)
    samples: list[dict[str, Any]] = []
    eligible_rows = 0
    total_rows = 0
    unique_dates: set[str] = set()
    source_counts: Counter[str] = Counter()
    year_counts: Counter[str] = Counter()
    source_ranges: dict[str, dict[str, Any]] = {}

    for parquet_file in parquet_files:
        table = pq.read_table(parquet_file, columns=NAV_COLUMNS)
        codes = [int(code) for code in table.column("scheme_code").to_pylist()]
        dates = [_date_to_iso(value) for value in table.column("nav_date").to_pylist()]
        navs = [str(value) for value in table.column("nav").to_pylist()]
        sources = [str(value) for value in table.column("source").to_pylist()]
        raw_files = [str(value) for value in table.column("raw_file").to_pylist()]
        row_hashes = [str(value) for value in table.column("row_hash").to_pylist()]

        for code, nav_date, nav, source, raw_file, row_hash in zip(
            codes, dates, navs, sources, raw_files, row_hashes, strict=True
        ):
            total_rows += 1
            unique_dates.add(nav_date)
            source_counts[source] += 1
            year_counts[nav_date[:4]] += 1

            bounds = source_ranges.setdefault(
                source,
                {"rows": 0, "min_date": nav_date, "max_date": nav_date},
            )
            bounds["rows"] = int(bounds["rows"]) + 1
            if nav_date < str(bounds["min_date"]):
                bounds["min_date"] = nav_date
            if nav_date > str(bounds["max_date"]):
                bounds["max_date"] = nav_date

            if scheme_code is not None and code != scheme_code:
                continue

            eligible_rows += 1
            row = {
                "scheme_code": code,
                "nav_date": nav_date,
                "nav": nav,
                "source": source,
                "raw_file": raw_file,
                "row_hash": row_hash,
            }

            if sample_size <= 0:
                continue
            if len(samples) < sample_size:
                samples.append(row)
            else:
                idx = rng.randint(0, eligible_rows - 1)
                if idx < sample_size:
                    samples[idx] = row

    inventory = {
        "scheme_rows": scheme_rows,
        "unique_scheme_codes": unique_scheme_codes,
        "nav_rows": total_rows,
        "unique_nav_dates": len(unique_dates),
        "min_nav_date": min(unique_dates) if unique_dates else None,
        "max_nav_date": max(unique_dates) if unique_dates else None,
        "partition_count": len(parquet_files),
        "source_counts": dict(source_counts),
        "source_date_ranges": source_ranges,
        "year_counts": {year: year_counts[year] for year in sorted(year_counts)},
    }
    return inventory, samples, eligible_rows


def _amfi_check_for_sample(
    row: dict[str, Any],
    root: Path,
    cache: dict[tuple[str, str], dict[tuple[int, str], str]],
) -> AuditCheck:
    source = str(row["source"])
    if source not in {"amfi_snapshot", "amfi_history"}:
        return AuditCheck(status="unsupported_source", detail=f"source={source}")

    raw_file = str(row["raw_file"])
    raw_path = _path_for_raw(raw_file, root)
    if not raw_path.exists():
        return AuditCheck(status="raw_missing", detail=str(raw_path))

    cache_key = (str(raw_path), source)
    if cache_key not in cache:
        try:
            text = raw_path.read_text()
        except OSError as exc:
            return AuditCheck(status="raw_unreadable", detail=str(exc))

        parsed = parse_amfi_text(text, source=source, raw_file=str(raw_path))
        cache[cache_key] = {
            (fact.scheme_code, fact.nav_date.isoformat()): fact.nav
            for fact in parsed.nav_facts
        }

    match_key = (int(row["scheme_code"]), str(row["nav_date"]))
    observed = cache[cache_key].get(match_key)
    if observed is None:
        return AuditCheck(status="missing")
    if _navs_match(str(row["nav"]), observed):
        return AuditCheck(status="match", observed_nav=observed)
    return AuditCheck(status="mismatch", observed_nav=observed)


def _mfapi_check_for_sample(
    row: dict[str, Any],
    cache: dict[int, tuple[str, dict[str, str]]],
    client: MFAPIClient,
) -> AuditCheck:
    scheme_code = int(row["scheme_code"])
    nav_date = str(row["nav_date"])

    if scheme_code not in cache:
        try:
            response = client.fetch_scheme_history(scheme_code)
            payload = response.json()
        except Exception as exc:  # pragma: no cover - network failure path
            cache[scheme_code] = ("fetch_error", {"detail": str(exc)})
        else:
            if not isinstance(payload, dict):
                cache[scheme_code] = ("parse_error", {"detail": "non-object MFAPI payload"})
            else:
                history_map: dict[str, str] = {}
                for entry in payload.get("data", []):
                    if not isinstance(entry, dict):
                        continue
                    raw_date = entry.get("date")
                    raw_nav = entry.get("nav")
                    if not isinstance(raw_date, str) or not isinstance(raw_nav, str):
                        continue
                    try:
                        iso_date = datetime.strptime(raw_date, "%d-%m-%Y").date().isoformat()
                    except ValueError:
                        continue
                    history_map[iso_date] = raw_nav
                cache[scheme_code] = ("ok", history_map)

    status, data = cache[scheme_code]
    if status != "ok":
        detail = None
        if "detail" in data:
            detail = str(data["detail"])
        return AuditCheck(status=status, detail=detail)

    observed = data.get(nav_date)
    if observed is None:
        return AuditCheck(status="missing")
    if _navs_match(str(row["nav"]), observed):
        return AuditCheck(status="match", observed_nav=observed)
    return AuditCheck(status="mismatch", observed_nav=observed)


def _build_assessment(samples: list[AuditSample]) -> dict[str, Any]:
    amfi_counts = Counter(sample.amfi_check.status for sample in samples)
    mfapi_counts = Counter(sample.mfapi_check.status for sample in samples)

    overall_status = "pass"
    if any(amfi_counts.get(key, 0) > 0 for key in ("mismatch", "missing", "raw_missing", "raw_unreadable")):
        overall_status = "fail"
    elif any(mfapi_counts.get(key, 0) > 0 for key in ("mismatch", "missing", "fetch_error", "parse_error")):
        overall_status = "warn"

    return {
        "overall_status": overall_status,
        "amfi_status_counts": dict(amfi_counts),
        "mfapi_status_counts": dict(mfapi_counts),
    }


def _quality_report_path(root: Path) -> Path:
    return config.reports_dir(root) / "quality" / "latest.json"


def _write_report(report: AuditReport, root: Path) -> Path:
    path = _quality_report_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(report), indent=2))
    return path


def run_post_run_audit(
    root: Path | None = None,
    *,
    sample_size: int = 25,
    seed: int = 7,
    scheme_code: int | None = None,
) -> tuple[AuditReport, Path]:
    """Audit curated NAV outputs against AMFI raw artifacts and MFAPI history."""
    project_root = root or config.project_root()
    inventory, sampled_rows, eligible_rows = _build_inventory_and_sample(
        project_root,
        sample_size=sample_size,
        seed=seed,
        scheme_code=scheme_code,
    )
    _, _, scheme_lookup = _load_scheme_lookup(project_root)

    amfi_cache: dict[tuple[str, str], dict[tuple[int, str], str]] = {}
    mfapi_cache: dict[int, tuple[str, dict[str, str]]] = {}
    mfapi_client = MFAPIClient()
    samples: list[AuditSample] = []

    for row in sampled_rows:
        code = int(row["scheme_code"])
        scheme_name, fund_house = scheme_lookup.get(code, ("", ""))
        samples.append(
            AuditSample(
                scheme_code=code,
                scheme_name=scheme_name,
                fund_house=fund_house,
                nav_date=str(row["nav_date"]),
                nav=str(row["nav"]),
                source=str(row["source"]),
                raw_file=str(row["raw_file"]),
                row_hash=str(row["row_hash"]),
                amfi_check=_amfi_check_for_sample(row, project_root, amfi_cache),
                mfapi_check=_mfapi_check_for_sample(row, mfapi_cache, mfapi_client),
            )
        )

    report = AuditReport(
        generated_at=datetime.now().isoformat(),
        sample_size_requested=sample_size,
        sample_size_selected=len(samples),
        eligible_rows=eligible_rows,
        scheme_code_filter=scheme_code,
        seed=seed,
        inventory=inventory,
        assessment=_build_assessment(samples),
        samples=samples,
    )
    path = _write_report(report, project_root)
    return report, path


def _print_summary(report: AuditReport, path: Path) -> None:
    inventory = report.inventory
    assessment = report.assessment
    print("Inventory")
    print(f"  Schemes: {inventory['scheme_rows']:,} rows / {inventory['unique_scheme_codes']:,} unique codes")
    print(
        f"  NAV facts: {inventory['nav_rows']:,} rows across "
        f"{inventory['unique_nav_dates']:,} dates"
    )
    print(
        f"  Date range: {inventory['min_nav_date']} -> {inventory['max_nav_date']}"
    )
    print(f"  Sources: {inventory['source_counts']}")
    print(f"  Partitions: {inventory['partition_count']}")
    print("Assessment")
    print(
        f"  Status: {assessment['overall_status']} | "
        f"AMFI={assessment['amfi_status_counts']} | "
        f"MFAPI={assessment['mfapi_status_counts']}"
    )
    print(f"  Sampled rows: {report.sample_size_selected} of {report.eligible_rows}")
    print(f"Report: {path}")


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Post-run audit for curated NAV outputs.")
    parser.add_argument("--sample", type=int, default=25, help="Sample size for NAV facts.")
    parser.add_argument("--seed", type=int, default=7, help="Random seed for deterministic sampling.")
    parser.add_argument("--scheme-code", type=int, default=None, help="Restrict the audit to one scheme code.")
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Project root containing data/, state/, and reports/.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    try:
        report, path = run_post_run_audit(
            root=args.root,
            sample_size=args.sample,
            seed=args.seed,
            scheme_code=args.scheme_code,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    _print_summary(report, path)
    status = str(report.assessment["overall_status"])
    return 0 if status in {"pass", "warn"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
