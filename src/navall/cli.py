"""NAVAll CLI — Typer-based command interface."""

from __future__ import annotations

import typer

from navall import __version__

app = typer.Typer(
    name="navall",
    help="File-first ingestion system for Indian mutual fund NAV history.",
    no_args_is_help=True,
)

# ---------------------------------------------------------------------------
# Sub-command groups
# ---------------------------------------------------------------------------

sources_app = typer.Typer(help="Source connectivity checks.")
app.add_typer(sources_app, name="sources")

# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@app.command()
def version() -> None:
    """Print the NAVAll version."""
    typer.echo(f"navall {__version__}")


@sources_app.command("check")
def sources_check() -> None:
    """Validate reachability and response signatures for AMFI and MFAPI."""
    import json

    from rich.console import Console

    from navall.sources.amfi import AMFIClient
    from navall.sources.mfapi import MFAPIClient

    console = Console()
    console.print("[bold]Checking AMFI...[/bold]")
    amfi_health = AMFIClient().check_health()
    console.print(json.dumps(amfi_health, indent=2))

    console.print("\n[bold]Checking MFAPI...[/bold]")
    mfapi_health = MFAPIClient().check_health()
    console.print(json.dumps(mfapi_health, indent=2))

    # Determine overall success
    ok = (
        amfi_health.get("snapshot_status") == 200
        and amfi_health.get("snapshot_is_delimited") is True
        and mfapi_health.get("catalog_status") == 200
        and mfapi_health.get("catalog_is_json_list") is True
    )
    if ok:
        console.print("\n[green bold]All sources healthy.[/green bold]")
    else:
        console.print("\n[red bold]One or more sources unhealthy.[/red bold]")
        raise typer.Exit(1)


@app.command("bootstrap")
def bootstrap_schemes() -> None:
    """Build or refresh the canonical scheme master from AMFI snapshot."""
    from navall.config import ensure_dirs
    from navall.pipelines.bootstrap import run_bootstrap

    ensure_dirs()
    ok = run_bootstrap()
    if not ok:
        raise typer.Exit(1)


@app.command("backfill")
def backfill_amfi(
    from_date: str = typer.Option(..., "--from", help="Start date YYYY-MM-DD"),
    to_date: str = typer.Option(..., "--to", help="End date YYYY-MM-DD"),
    no_resume: bool = typer.Option(False, "--no-resume", help="Ignore checkpoint"),
) -> None:
    """Backfill AMFI historical daily NAV data for a date range."""
    from datetime import date as date_type

    from navall.config import ensure_dirs
    from navall.pipelines.backfill import run_backfill

    ensure_dirs()
    start = date_type.fromisoformat(from_date)
    end = date_type.fromisoformat(to_date)
    ok = run_backfill(start, end, resume=not no_resume)
    if not ok:
        raise typer.Exit(1)


@app.command("sync")
def sync_daily(
    date: str = typer.Option("today", "--date", help="Date YYYY-MM-DD or 'today'"),
) -> None:
    """Run the current-day refresh workflow."""
    from datetime import date as date_type

    from navall.config import ensure_dirs
    from navall.pipelines.sync import run_sync

    ensure_dirs()
    target = None if date == "today" else date_type.fromisoformat(date)
    ok = run_sync(target_date=target)
    if not ok:
        raise typer.Exit(1)


@app.command("reconcile")
def reconcile_mfapi(
    scheme_code: int | None = typer.Option(None, "--scheme-code", help="Single scheme code"),
    sample: int | None = typer.Option(None, "--sample", help="Random sample size"),
) -> None:
    """Reconcile MFAPI data against AMFI-derived records."""
    typer.echo("reconcile mfapi: not yet implemented")
    raise typer.Exit(1)


@app.command("validate")
def validate() -> None:
    """Run contract, schema, and data-shape checks."""
    from rich.console import Console

    from navall.validation.checks import run_all_checks

    console = Console()
    result = run_all_checks()

    console.print(
        f"Checks: {result.checks_passed}/{result.checks_run} passed"
    )
    if result.issues:
        for issue in result.issues:
            console.print(f"  [red]FAIL:[/red] {issue}")
        raise typer.Exit(1)
    else:
        console.print("[green bold]All validation checks passed.[/green bold]")


@app.command("report")
def report_gaps() -> None:
    """Produce a structured report of coverage gaps."""
    from rich.console import Console

    from navall.reporting.gaps import (
        generate_pre2006_gap,
        read_gap_report,
        write_gap_report,
    )

    console = Console()

    # Always include the known pre-2006 gap
    gaps = [generate_pre2006_gap()]

    # Merge with any existing gap report
    existing = read_gap_report()
    if existing and isinstance(existing.get("gaps"), list):
        import contextlib

        from navall.contracts.gap_ledger import GapEntry

        for g in existing["gaps"]:
            with contextlib.suppress(Exception):
                gaps.append(GapEntry(**g))

    path = write_gap_report(gaps)
    console.print(f"Gap report: {path}")
    console.print(f"  Total gaps: {len(gaps)}")
    for g in gaps[:10]:
        console.print(
            f"  [{g.status}] {g.start_date} → {g.end_date}: {g.reason}"
        )
