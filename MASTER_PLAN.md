# NAVAll India NAV History Ingestion

## Mission
Build a file-first data ingestion system that collects Indian mutual fund NAV history since inception wherever publicly obtainable, using AMFI as the source of truth and MFAPI as a supporting source for discovery, convenience, and validation.

The repository exists to do one job well:
- bootstrap a canonical scheme master
- backfill historical NAV data at daily granularity
- keep daily NAV data refreshed
- preserve raw source artifacts for auditability
- produce curated analytics-ready datasets
- surface legacy and source gaps explicitly instead of hiding them

This is not a general fintech platform, web app, or multi-service system. Lean v1 is a Python worker + CLI + datasets + documentation.

## Product Definition
### Primary user
An engineer, analyst, or autonomous agent who wants a reproducible local pipeline for Indian mutual fund NAV history ingestion.

### Primary deliverable
File-based outputs, not a database:
- raw landed payloads
- curated Parquet datasets
- JSON state and manifest files
- JSON/Markdown reports for coverage and gaps

### Success statement
A fresh clone can:
1. validate upstream sources
2. ingest the latest full AMFI snapshot
3. backfill historical daily AMFI data from 15-Dec-2006 onward
4. maintain a resumable sync state
5. validate and materialize curated Parquet outputs
6. report unresolved pre-2006 and other coverage gaps clearly

## Source Strategy
### Authoritative sources
1. `https://portal.amfiindia.com/spages/NAVAll.txt`
2. `https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?frmdt=DD-Mon-YYYY`

### Supporting sources
1. `https://api.mfapi.in/mf`
2. `https://api.mfapi.in/mf/<schemeCode>`

### Observed source behavior as of 2026-03-27
- `https://www.amfiindia.com/spages/NAVAll.txt` redirects to `https://portal.amfiindia.com/spages/NAVAll.txt`
- `DownloadNAVHistoryReport_Po.aspx?frmdt=15-Dec-2006` returns semicolon-delimited text with mixed context lines and scheme rows
- `DownloadNAVHistoryReport_Po.aspx?frmdt=30-Dec-2005` returns HTML instead of a parseable text dump
- MFAPI returns JSON for scheme catalogs and scheme history

### Source trust rules
- Prefer AMFI over MFAPI for canonical values.
- Use MFAPI to seed metadata, spot-check history, and support validation.
- Never silently overwrite AMFI-confirmed values with MFAPI values.
- When AMFI cannot provide a parseable historical dump, record a gap instead of inventing data.

## Architecture
### High-level shape
Single Python package managed with `uv`, exposed through a Typer CLI, with file-based state and data outputs.

### Repo layout
```text
.
├── AGENTS.md
├── MASTER_PLAN.md
├── SCOPE.md
├── DONE_CRITERIA.md
├── BLOCKERS.md
├── TASKS.md
├── DECISIONS.md
├── PROGRESS.md
├── README.md
├── pyproject.toml
├── src/navall/
│   ├── cli.py
│   ├── config.py
│   ├── contracts/
│   ├── sources/
│   ├── parsers/
│   ├── pipelines/
│   ├── storage/
│   ├── validation/
│   └── reporting/
├── tests/
│   ├── fixtures/
│   ├── unit/
│   └── integration/
├── data/
│   ├── raw/
│   ├── staging/
│   └── curated/
├── state/
├── reports/
└── agents/
    ├── README.md
    ├── roles/
    ├── checklists/
    └── prompts/
```

### Runtime model
- CLI commands orchestrate fetch, parse, normalize, validate, and report operations.
- Raw payloads are always persisted before parsing.
- Curated Parquet outputs are generated from normalized records.
- Run manifests and checkpoints make the pipeline resumable and auditable.

## Canonical Data Contracts
These are protected contracts. Any material change requires updates to `DECISIONS.md`, `TASKS.md`, and `PROGRESS.md`.

### Scheme contract
- `scheme_code`: integer, required, unique per scheme
- `scheme_name`: string, exact raw display name
- `fund_house`: string, extracted from AMFI context or MFAPI metadata
- `scheme_type`: string, source category family
- `scheme_category`: string, normalized human-readable category line
- `isin_growth`: string nullable
- `isin_div_reinvestment`: string nullable
- `source_first_seen_at`: timestamp
- `source_last_seen_at`: timestamp
- `is_active_guess`: boolean

### NAV fact contract
- `scheme_code`: integer
- `nav_date`: date
- `nav`: decimal as string during parsing, normalized numeric in curated outputs
- `repurchase_price`: decimal nullable
- `sale_price`: decimal nullable
- `source`: enum-like string such as `amfi_snapshot`, `amfi_history`, `mfapi_history`
- `raw_file`: relative file path to landed artifact
- `ingested_at`: timestamp
- `row_hash`: deterministic hash of canonical row content

Primary uniqueness rule:
- `(scheme_code, nav_date)` for canonical curated history

### Fetch manifest contract
- `run_id`
- `source`
- `request_url`
- `requested_for`
- `http_status`
- `content_type`
- `sha256`
- `saved_path`
- `parse_status`
- `row_count`
- `error`
- `started_at`
- `finished_at`

### Gap ledger contract
- `gap_id`
- `scheme_code` nullable
- `start_date`
- `end_date`
- `reason`
- `source_attempted`
- `evidence_path`
- `status`
- `detected_at`

## Parsing and Normalization Rules
### AMFI current snapshot
- Header line identifies the snapshot schema.
- Category and section headers appear as plain text lines.
- Fund house names appear as plain text lines.
- Scheme rows are semicolon-delimited and should be parsed only when they match the row schema.

### AMFI historical daily dumps
- Same mixed-content structure as the current snapshot but with more columns.
- A parseable response contains the delimited header and scheme rows.
- An HTML response means unsupported legacy date, source fallback page, or other non-data condition.

### Row handling rules
- Carry the most recent category and fund house context forward to each parsed scheme row.
- Preserve raw scheme names exactly.
- Treat each scheme code as a separate series even if names are visually similar.
- Never collapse Direct, Regular, Growth, IDCW, Dividend, or plan variants.
- Keep exact raw artifacts so parsing can be replayed later.

### Deduplication and conflict rules
- Deduplicate canonical facts on `(scheme_code, nav_date)`.
- If two rows for the same key disagree:
  - preserve both raw artifacts
  - surface a validation conflict
  - do not silently choose a winner

## CLI Plan
### `navall sources check`
Validates reachability and response signatures for AMFI and MFAPI.

Outputs:
- source health summary
- observed content types
- route redirect notes

### `navall bootstrap schemes`
Builds or refreshes the canonical scheme master from the current AMFI snapshot, optionally enriched by MFAPI catalog metadata.

Outputs:
- `data/curated/schemes.parquet`
- raw landed AMFI snapshot
- run manifest

### `navall backfill amfi --from YYYY-MM-DD --to YYYY-MM-DD`
Iterates day by day over AMFI historical all-fund endpoint.

Behavior:
- fetch daily file
- persist raw payload
- parse if semicolon-delimited
- skip as non-data if expected non-trading day
- emit gap record if a date should be data-bearing but returns unsupported HTML or other unparseable content
- update checkpoint so the run can resume

Outputs:
- raw files under `data/raw/amfi/history/`
- staged rows under `data/staging/`
- curated partitions under `data/curated/nav_history/`
- gap ledger entries

### `navall sync daily --date YYYY-MM-DD|today`
Runs the current-day refresh workflow using AMFI snapshot, then updates curated outputs and manifests.

### `navall reconcile mfapi --scheme-code <code>|--sample N`
Uses MFAPI for validation, catalog fill-in, or targeted comparison against AMFI-derived records.

### `navall validate`
Runs contract, schema, and data-shape checks.

### `navall report gaps`
Produces a structured and readable report of legacy coverage gaps and other unresolved issues.

## Storage Plan
### Raw landing
- Every upstream response is saved exactly once per request.
- File naming includes source, logical request target, and timestamp.
- Raw files are immutable after landing.

### Staging
- Parsed intermediate records can be written as JSONL or Parquet before compaction.
- Staging is disposable and reproducible from raw data.

### Curated
- `data/curated/schemes.parquet`
- `data/curated/nav_history/year=YYYY/month=MM/*.parquet`

### State
- resumable checkpoints for backfill
- last successful sync metadata
- validation state

### Reports
- `reports/gaps/latest.json`
- `reports/runs/<run_id>.json`
- optional Markdown summaries for human review

## Milestones
### Milestone 1: Governance and scaffold
- create source-of-truth docs
- create package structure
- create toolchain baseline
- create agent runbooks

### Milestone 2: Contracts and CLI shell
- implement config loading
- implement contract models
- implement command surface

### Milestone 3: Source clients
- implement AMFI snapshot fetcher
- implement AMFI historical daily fetcher
- implement MFAPI catalog/history clients

### Milestone 4: Parsing and normalization
- parse mixed-content AMFI text files
- normalize scheme and NAV records
- persist raw, staging, and curated outputs

### Milestone 5: Backfill and daily sync
- implement resumable historical loop
- implement daily refresh
- materialize manifests and checkpoints

### Milestone 6: Validation and reports
- implement gap ledger
- implement validation suite
- implement run and coverage reporting

### Milestone 7: Hardening
- test fixtures
- integration tests
- docs polish
- agent handoff polish

## Testing Strategy
### Unit tests
- source response classifiers
- AMFI row parsers
- metadata extraction
- row hashing
- conflict detection

### Fixture integration tests
- current AMFI snapshot sample
- valid historical AMFI daily sample from 15-Dec-2006
- invalid HTML AMFI response sample from 30-Dec-2005
- MFAPI catalog sample
- MFAPI scheme history sample

### Workflow tests
- first bootstrap run
- resumable backfill rerun
- daily sync rerun idempotency
- validation failure on malformed rows
- gap reporting output generation

## Non-goals for v1
- no web UI
- no warehouse or OLAP system
- no Postgres or Redis requirement
- no AMC-specific archive scrapers yet
- no premium research features
- no factor scoring, compare engine, or public pages

## Acceptance Standard
The repository is complete for v1 when:
- a new agent can understand the repo from docs alone
- the CLI can run locally with documented commands
- the AMFI snapshot and historical pipeline work on live sources
- curated Parquet outputs are produced
- reruns are safe and resumable
- unresolved legacy gaps are explicit and queryable
- docs reflect the implemented reality
