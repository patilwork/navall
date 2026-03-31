# Decisions

## 2026-03-27

### D-001: File-first architecture
Decision:
Use file-based outputs as the v1 system of record rather than a database-backed architecture.

Why:
- the repo is greenfield and focused on ingestion, not serving queries
- files are simpler to audit, replay, and move
- Parquet plus JSON state is enough for local and batch workflows

Consequence:
- Postgres and Redis are intentionally excluded from v1
- canonical outputs live under `data/`, `state/`, and `reports/`

### D-002: AMFI is the source of truth
Decision:
Treat AMFI endpoints as canonical whenever they return parseable data. Use MFAPI only for discovery, convenience, and validation.

Why:
- AMFI is the official industry source
- MFAPI is helpful but unofficial

Consequence:
- MFAPI cannot silently overwrite AMFI-derived canonical values
- reconciliation logic must preserve disagreements as validation outputs

### D-003: Historical bulk backfill starts from 2006-12-15
Decision:
Anchor the initial historical all-funds backfill around the earliest confirmed parseable AMFI daily dump date observed during planning, 2006-12-15.

Why:
- live probing showed a valid delimited response at `15-Dec-2006`
- live probing showed HTML fallback at `30-Dec-2005`

Consequence:
- pre-2006 completeness is explicitly treated as a gap-reporting problem in v1
- AMC-specific legacy connectors are deferred

### D-004: Legacy gaps are first-class outputs
Decision:
Do not hide or hand-wave missing inception history. Emit a structured gap ledger.

Why:
- the user asked for since-inception coverage
- public sources do not guarantee complete bulk history for legacy schemes

Consequence:
- gap reporting is part of the core product, not a nice-to-have

### D-005: Multi-agent collaboration is repo-native
Decision:
Create explicit role docs, prompts, and checklists inside the repo so additional AI agents can execute safely.

Why:
- the user asked for a team-of-agents executable project directory
- protected contracts and shared docs need explicit ownership

Consequence:
- `agents/` is a required part of v1 bootstrap, not optional documentation

### D-006: Python 3.12 pinned for pyarrow compatibility
Decision:
Set `requires-python = ">=3.11,<3.14"` and pin uv to Python 3.12 for development.

Why:
- pyarrow 18.x does not build from source on Python 3.14
- Python 3.12 has pre-built wheels for all dependencies

Consequence:
- developers need Python 3.12 or 3.13 installed
- can relax upper bound when pyarrow ships 3.14 wheels

### D-007: Contracts use timezone-aware UTC datetimes
Decision:
All Pydantic contract timestamp fields use `datetime.now(UTC)` instead of deprecated `datetime.utcnow()`.

Why:
- `utcnow()` is deprecated in Python 3.12+
- timezone-aware datetimes prevent subtle comparison bugs

Consequence:
- all timestamps in contracts and state files carry UTC tzinfo

### D-008: AMFI snapshot and history have different column layouts
Decision:
Detect the column layout from the header line instead of hardcoding column indices.

Why:
- live AMFI snapshot (NAVAll.txt) has 6 columns: Code; ISIN Growth; ISIN Div; Name; NAV; Date
- live AMFI history has 8 columns with different order: Code; Name; ISIN Growth; ISIN Div; NAV; Repurchase; Sale; Date
- the parser must handle both from a single code path

Consequence:
- `_detect_layout()` maps column names to indices at parse time
- the parser is robust to future column reordering as long as header keywords are stable

## 2026-03-31

### D-009: Long historical backfills run operationally in bounded chunks
Decision:
For large historical ranges, prefer an external chunked runner that invokes the existing resumable backfill command over smaller date windows.

Why:
- the current backfill pipeline accumulates parsed facts until a run finishes
- a full 2007-2026 run stopped mid-way after landing raw files and advancing the checkpoint
- bounded windows preserve the existing contracts while reducing operational risk

Consequence:
- long catch-up runs should use `scripts/run_backfill_chunked.sh`
- protected contracts and the Python ingestion logic remain unchanged

### D-010: Curated history can be rebuilt from landed AMFI raw artifacts
Decision:
When historical backfill materialization is incomplete, rebuild curated `nav_history` from the latest landed AMFI raw files per date instead of refetching.

Why:
- the raw AMFI artifacts are the durable evidence layer
- the backfill process can succeed at landing raw files even when curated monthly partitions are incomplete
- rebuilding from landed artifacts preserves the observed source payloads while avoiding new upstream fetches

Consequence:
- `scripts/rebuild_nav_history_from_raw.py` is the repair path for curated history gaps
- repaired share bundles should be built from the rebuilt curated outputs, not the stale partitions
