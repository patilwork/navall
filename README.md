# NAVAll

NAVAll is a file-first ingestion system for Indian mutual fund NAV history. It pulls from AMFI as the official source, uses MFAPI as a supporting source for discovery and validation, preserves raw payloads, and materializes curated Parquet datasets plus structured gap reports.

## Quick Start

```bash
# Install with uv (requires Python 3.11–3.13)
uv sync --python 3.12

# Check source connectivity
uv run navall sources check

# Bootstrap scheme master from live AMFI snapshot
uv run navall bootstrap

# Backfill historical NAV data for a date range
uv run navall backfill --from 2006-12-15 --to 2006-12-31

# Run daily sync (today's snapshot)
uv run navall sync

# Validate curated outputs
uv run navall validate

# Generate gap report
uv run navall report

# Run tests
uv run pytest tests/ -v
```

## Commands

| Command | Description |
|---------|-------------|
| `navall version` | Print version |
| `navall sources check` | Validate AMFI and MFAPI reachability |
| `navall bootstrap` | Fetch AMFI snapshot → parse → produce `schemes.parquet` + NAV history |
| `navall backfill --from YYYY-MM-DD --to YYYY-MM-DD` | Backfill AMFI historical daily NAV data (resumable) |
| `navall sync [--date YYYY-MM-DD]` | Daily refresh from AMFI snapshot |
| `navall reconcile --scheme-code N \| --sample N` | Reconcile MFAPI against AMFI (stub) |
| `navall validate` | Run schema, contract, and data quality checks |
| `navall report` | Generate structured gap report |

## Outputs

```
data/raw/amfi/          # Raw AMFI snapshots and history files
data/raw/mfapi/         # Raw MFAPI catalog and scheme history
data/staging/           # Intermediate JSONL files
data/curated/
  schemes.parquet       # Canonical scheme master
  nav_history/          # Partitioned by year=YYYY/month=MM
    year=2024/month=06/data.parquet
state/
  backfill_checkpoint.json  # Resumable backfill state
reports/
  gaps/latest.json      # Coverage gap ledger
  runs/<run_id>.json    # Per-run manifest
```

## Architecture

- **Single Python package** managed with `uv`, built with `hatchling`
- **Typer CLI** for all operations
- **Pydantic models** for canonical data contracts (Scheme, NAVFact, FetchManifest, GapEntry)
- **httpx** for HTTP fetching with redirect following
- **PyArrow** for Parquet I/O
- **File-based state** — no database required

## Source Notes
- AMFI snapshot: `https://portal.amfiindia.com/spages/NAVAll.txt`
- AMFI historical daily: `https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?frmdt=DD-Mon-YYYY`
- MFAPI catalog: `https://api.mfapi.in/mf`
- MFAPI scheme history: `https://api.mfapi.in/mf/<schemeCode>`

As observed on 2026-03-27:
- `15-Dec-2006` from AMFI history returned parseable delimited text
- `30-Dec-2005` returned HTML fallback (pre-2006 gap)

## Development

```bash
uv run ruff check src/ tests/    # Lint
uv run pytest tests/ -v          # Tests
```

## Repo Workflow
1. Read `MASTER_PLAN.md`, `SCOPE.md`, `DONE_CRITERIA.md`, and `BLOCKERS.md`.
2. Use `TASKS.md` to pick the next milestone task.
3. Record non-trivial decisions in `DECISIONS.md`.
4. Add a dated entry to `PROGRESS.md` after every code update session.
5. Preserve the protected contracts described in `MASTER_PLAN.md`.

## Agent Workflow
See `AGENTS.md` and the `agents/` directory for role boundaries, checklists, and handoff templates.
