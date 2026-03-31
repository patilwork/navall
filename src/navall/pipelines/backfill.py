"""Backfill pipeline — iterate AMFI historical daily endpoint over a date range."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from rich.console import Console

from navall.contracts.manifest import FetchManifestEntry
from navall.parsers.amfi import parse_amfi_text
from navall.sources.amfi import (
    AMFIClient,
    is_delimited_text,
    is_html_fallback,
    save_history_raw,
)
from navall.storage.checkpoint import read_checkpoint, write_checkpoint
from navall.storage.writer import (
    write_nav_history_parquet,
    write_run_manifest,
    write_staging_jsonl,
)

console = Console()


def _date_range(start: date, end: date) -> list[date]:
    """Generate an inclusive list of dates from start to end."""
    days: list[date] = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def run_backfill(
    from_date: date,
    to_date: date,
    root: Path | None = None,
    resume: bool = True,
) -> bool:
    """Execute the backfill pipeline for a date range. Returns True on success."""
    run_id = f"backfill-{uuid.uuid4().hex[:8]}"
    console.print(
        f"[bold]Backfill run: {run_id}[/bold]  "
        f"{from_date.isoformat()} → {to_date.isoformat()}"
    )

    # Check for resume
    effective_start = from_date
    if resume:
        ckpt = read_checkpoint(root)
        if ckpt and ckpt.get("last_completed_date"):
            last_done = date.fromisoformat(ckpt["last_completed_date"])
            if last_done >= from_date:
                effective_start = last_done + timedelta(days=1)
                console.print(
                    f"  Resuming from checkpoint: last completed {last_done.isoformat()}"
                )

    if effective_start > to_date:
        console.print("[green]Nothing to backfill — range already completed.[/green]")
        return True

    dates = _date_range(effective_start, to_date)
    console.print(f"  Processing {len(dates)} date(s)...")

    client = AMFIClient()
    manifests: list[dict[str, object]] = []
    all_facts = []
    errors_total = 0

    for d in dates:
        manifest = FetchManifestEntry(
            run_id=run_id,
            source="amfi_history",
            request_url=f"amfi_history/{d.isoformat()}",
            requested_for=d.isoformat(),
        )

        try:
            resp = client.fetch_history(d)
        except Exception as e:
            manifest.error = str(e)
            manifest.parse_status = "error"
            manifest.finished_at = datetime.now()
            manifests.append(manifest.model_dump())
            errors_total += 1
            console.print(f"  [red]{d}: fetch error — {e}[/red]")
            continue

        manifest.http_status = resp.status_code
        manifest.content_type = resp.headers.get("content-type", "")

        # Save raw
        raw_path, sha = save_history_raw(resp.content, d, root)
        manifest.sha256 = sha
        manifest.saved_path = str(raw_path)

        text = resp.text

        # Classify response
        if is_html_fallback(text):
            manifest.parse_status = "html_fallback"
            manifest.finished_at = datetime.now()
            manifests.append(manifest.model_dump())
            console.print(f"  {d}: HTML fallback (non-trading day or unsupported)")
            write_checkpoint(d, run_id, root)
            continue

        if not is_delimited_text(text):
            manifest.parse_status = "skipped"
            manifest.finished_at = datetime.now()
            manifests.append(manifest.model_dump())
            console.print(f"  {d}: not parseable (skipped)")
            write_checkpoint(d, run_id, root)
            continue

        # Parse
        result = parse_amfi_text(text, source="amfi_history", raw_file=str(raw_path))
        manifest.parse_status = "ok"
        manifest.row_count = result.row_count
        manifest.finished_at = datetime.now()
        manifests.append(manifest.model_dump())

        all_facts.extend(result.nav_facts)
        console.print(f"  {d}: {result.row_count} rows parsed")

        if result.errors:
            errors_total += len(result.errors)

        # Checkpoint after each date
        write_checkpoint(d, run_id, root)

    # Write accumulated outputs
    if all_facts:
        write_staging_jsonl(all_facts, f"backfill_{run_id}", root)
        nav_paths = write_nav_history_parquet(all_facts, root)
        console.print(
            f"\n  Total: {len(all_facts)} NAV facts → {len(nav_paths)} partition(s)"
        )

    write_run_manifest(manifests, run_id, root)

    if errors_total > 0:
        console.print(f"[yellow]Backfill done with {errors_total} error(s).[/yellow]")
    else:
        console.print(f"[green bold]Backfill complete: {run_id}[/green bold]")

    return errors_total == 0
