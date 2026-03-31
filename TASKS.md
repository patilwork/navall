# Tasks

## Active Milestone
### Milestone 7: Hardening and handoff
- [x] Update README with actual commands and smoke-run instructions
- [x] Add an operational chunked backfill wrapper for long resumable runs
- [x] Add a standalone curated-history rebuild tool from landed raw AMFI artifacts
- [ ] Add fixture-based integration tests (end-to-end bootstrap with fixture data)
- [ ] Polish agent prompts and checklists to match implementation
- [ ] Final lint, type-check, and test pass

## Done
### Milestone 6: Validation and reporting
- [x] Implement validation checks: schemes parquet, nav history, duplicate detection
- [x] Implement gap ledger generation (pre-2006 gap, backfill-derived gaps)
- [x] Implement gap report writer and reader
- [x] Wire up `navall validate` and `navall report` CLI commands
- [x] Add 8 validation tests and 6 reporting tests (76 total passing)

### Milestone 5: Backfill and daily sync
- [x] Implement bootstrap pipeline (fetch → parse → schemes.parquet + nav history)
- [x] Implement backfill pipeline with resumable checkpoint
- [x] Implement daily sync pipeline
- [x] Wire up `navall bootstrap`, `navall backfill`, `navall sync` CLI commands
- [x] Add checkpoint tests

### Milestone 4: Parsing and normalization
- [x] AMFI text parser with category/fund-house context carry-forward
- [x] Storage layer: staging JSONL, curated Parquet (schemes + partitioned nav history)
- [x] Run manifest JSON writer

### Milestone 3: Source clients
- [x] AMFI + MFAPI clients, response classifiers, raw landing helpers
- [x] `navall sources check` wired to live endpoints

### Milestone 2: Contracts and CLI shell
- [x] pyproject.toml, package skeleton, 4 contract models, config.py, CLI stubs

### Milestone 1: Governance and scaffold
- [x] All planning docs, agent roles, and runbooks
