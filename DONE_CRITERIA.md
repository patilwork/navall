# Done Criteria

v1 is complete when all of the following are true:

## Repo and docs
- `README.md` explains setup, commands, outputs, and limitations
- `MASTER_PLAN.md`, `SCOPE.md`, `DONE_CRITERIA.md`, `BLOCKERS.md`, `TASKS.md`, `DECISIONS.md`, and `PROGRESS.md` exist and reflect current reality
- `agents/` contains enough runbooks for another agent to contribute safely

## Tooling
- project installs with `uv sync`
- CLI is invokable locally
- test command is documented and runs

## Source connectivity
- AMFI snapshot source is fetchable
- AMFI historical daily source is fetchable
- MFAPI catalog source is fetchable
- source health check command reports meaningful failures

## Data ingestion
- current AMFI snapshot can be landed and parsed
- historical daily AMFI data can be backfilled from a user-provided date range
- a rerun does not duplicate canonical NAV rows
- daily sync can append the current date safely

## Outputs
- canonical scheme dataset is produced
- canonical NAV history dataset is produced in Parquet partitions
- run manifests are written
- checkpoints are written
- gap ledger is written

## Validation
- malformed source payloads are surfaced as parse or validation errors
- duplicate-key conflicts are surfaced and reported
- HTML fallback responses from AMFI historical endpoint are detected and handled explicitly

## Coverage transparency
- the system documents that pre-2006 history may be incomplete
- unresolved historical gaps are emitted in a structured report

## Quality
- unit tests cover core parsing and classification behavior
- fixture-based integration tests cover live-shape source samples
- the documented smoke workflow works end to end on a fresh repo
