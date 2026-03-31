"""Bootstrap pipeline — fetch AMFI snapshot, parse, produce schemes.parquet."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

from rich.console import Console

from navall.contracts.manifest import FetchManifestEntry
from navall.parsers.amfi import parse_amfi_text
from navall.sources.amfi import AMFIClient, is_delimited_text, save_raw
from navall.storage.writer import (
    write_nav_history_parquet,
    write_run_manifest,
    write_schemes_parquet,
    write_staging_jsonl,
)

console = Console()


def run_bootstrap(root: Path | None = None) -> bool:
    """Execute the bootstrap pipeline. Returns True on success."""
    run_id = f"bootstrap-{uuid.uuid4().hex[:8]}"
    console.print(f"[bold]Bootstrap run: {run_id}[/bold]")

    # 1. Fetch snapshot
    console.print("Fetching AMFI snapshot...")
    manifest = FetchManifestEntry(
        run_id=run_id,
        source="amfi_snapshot",
        request_url="https://portal.amfiindia.com/spages/NAVAll.txt",
        requested_for="current_snapshot",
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

    # 2. Save raw
    raw_path, sha = save_raw(resp.content, "snapshot", root)
    manifest.sha256 = sha
    manifest.saved_path = str(raw_path)
    console.print(f"  Saved raw: {raw_path.name} ({len(resp.content):,} bytes)")

    # 3. Classify and parse
    text = resp.text
    if not is_delimited_text(text):
        manifest.parse_status = "error"
        manifest.error = "Response is not delimited text"
        manifest.finished_at = datetime.now()
        write_run_manifest([manifest.model_dump()], run_id, root)
        console.print("[red]Snapshot is not parseable delimited text.[/red]")
        return False

    result = parse_amfi_text(text, source="amfi_snapshot", raw_file=str(raw_path))
    manifest.parse_status = "ok"
    manifest.row_count = result.row_count
    manifest.finished_at = datetime.now()

    console.print(
        f"  Parsed: {result.row_count} rows, "
        f"{len(result.schemes)} schemes, "
        f"{result.skipped_lines} skipped, "
        f"{len(result.errors)} errors"
    )

    if result.errors:
        for err in result.errors[:5]:
            console.print(f"  [yellow]  {err}[/yellow]")
        if len(result.errors) > 5:
            console.print(f"  [yellow]  ... and {len(result.errors) - 5} more[/yellow]")

    # 4. Deduplicate schemes by scheme_code (keep last seen)
    scheme_map: dict[int, object] = {}
    for s in result.schemes:
        scheme_map[s.scheme_code] = s
    unique_schemes = list(scheme_map.values())

    # 5. Write outputs
    staging_path = write_staging_jsonl(result.nav_facts, f"bootstrap_{run_id}", root)
    console.print(f"  Staging JSONL: {staging_path.name}")

    schemes_path = write_schemes_parquet(unique_schemes, root)  # type: ignore[arg-type]
    console.print(f"  Curated schemes: {schemes_path.name} ({len(unique_schemes)} schemes)")

    nav_paths = write_nav_history_parquet(result.nav_facts, root)
    console.print(f"  Curated NAV history: {len(nav_paths)} partition(s)")

    # 6. Write manifest
    write_run_manifest([manifest.model_dump()], run_id, root)
    console.print(f"[green bold]Bootstrap complete: {run_id}[/green bold]")
    return True
