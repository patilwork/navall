"""Daily sync pipeline — fetch today's AMFI snapshot and update curated outputs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pathlib import Path

from rich.console import Console

from navall.contracts.manifest import FetchManifestEntry
from navall.parsers.amfi import parse_amfi_text
from navall.sources.amfi import AMFIClient, is_delimited_text, save_raw
from navall.storage.writer import (
    write_nav_history_parquet,
    write_run_manifest,
    write_staging_jsonl,
)

console = Console()


def run_sync(
    target_date: date | None = None,
    root: Path | None = None,
) -> bool:
    """Execute the daily sync pipeline. Returns True on success."""
    if target_date is None:
        target_date = date.today()

    run_id = f"sync-{uuid.uuid4().hex[:8]}"
    console.print(f"[bold]Daily sync: {run_id}[/bold]  target={target_date.isoformat()}")

    manifest = FetchManifestEntry(
        run_id=run_id,
        source="amfi_snapshot",
        request_url="https://portal.amfiindia.com/spages/NAVAll.txt",
        requested_for=target_date.isoformat(),
    )

    client = AMFIClient()
    try:
        resp = client.fetch_snapshot()
    except Exception as e:
        manifest.error = str(e)
        manifest.finished_at = datetime.now()
        write_run_manifest([manifest.model_dump()], run_id, root)
        console.print(f"[red]Fetch failed: {e}[/red]")
        return False

    manifest.http_status = resp.status_code
    manifest.content_type = resp.headers.get("content-type", "")

    raw_path, sha = save_raw(resp.content, f"sync_{target_date.isoformat()}", root)
    manifest.sha256 = sha
    manifest.saved_path = str(raw_path)
    console.print(f"  Saved raw: {raw_path.name}")

    text = resp.text
    if not is_delimited_text(text):
        manifest.parse_status = "error"
        manifest.error = "Not delimited text"
        manifest.finished_at = datetime.now()
        write_run_manifest([manifest.model_dump()], run_id, root)
        console.print("[red]Snapshot not parseable.[/red]")
        return False

    result = parse_amfi_text(text, source="amfi_snapshot", raw_file=str(raw_path))
    manifest.parse_status = "ok"
    manifest.row_count = result.row_count
    manifest.finished_at = datetime.now()

    console.print(f"  Parsed: {result.row_count} rows, {result.skipped_lines} skipped")

    # Write outputs
    if result.nav_facts:
        write_staging_jsonl(result.nav_facts, f"sync_{run_id}", root)
        nav_paths = write_nav_history_parquet(result.nav_facts, root)
        console.print(f"  Written: {len(nav_paths)} partition(s)")

    write_run_manifest([manifest.model_dump()], run_id, root)
    console.print(f"[green bold]Sync complete: {run_id}[/green bold]")
    return True
