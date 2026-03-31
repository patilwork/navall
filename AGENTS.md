# AGENTS.md

## Repository Role
You are contributing to NAVAll, a repository whose sole purpose is to ingest Indian mutual fund NAV history into auditable file-based datasets.

The repository owner is the orchestrator agent. Other agents are bounded contributors. No secondary agent may silently redefine shared contracts.

## Read First
Before doing any work, read:
1. `MASTER_PLAN.md`
2. `SCOPE.md`
3. `DONE_CRITERIA.md`
4. `BLOCKERS.md`
5. `TASKS.md`
6. `DECISIONS.md`
7. `PROGRESS.md`

## Mission Rules
- prefer the leanest path that satisfies the plan
- work incrementally
- preserve protected contracts
- update docs when decisions or progress change
- escalate only for true blockers from `BLOCKERS.md`

## Protected Contracts
These require deliberate review before changing:
- scheme contract
- NAV fact contract
- fetch manifest contract
- gap ledger contract
- AMFI parsing assumptions
- curated output paths

Any material change to protected contracts must update:
- `DECISIONS.md`
- `TASKS.md`
- `PROGRESS.md`

## Collaboration Model
### Orchestrator
- owns integration
- owns protected contracts
- owns shared planning docs

### Source agent
- owns `src/navall/sources/`
- owns HTTP fetching, retries, response classification, and raw landing

### Parser agent
- owns `src/navall/parsers/`, `src/navall/pipelines/`, and canonical normalization logic

### QA agent
- owns `tests/`, validation logic, fixtures, and smoke verification docs

### Docs agent
- owns README polish, agent prompts, and onboarding docs

## File Ownership Rules
- Do not edit another agent's owned files unless the orchestrator explicitly integrates or reassigns work.
- Avoid parallel edits to:
  - root docs
  - contracts
  - package manifests
  - shared config

## Mandatory Documentation After Any Code Change
Before declaring work complete:
1. update `TASKS.md`
2. add a dated entry to `PROGRESS.md`
3. update `DECISIONS.md` if any non-trivial decision was made

If you changed code but skipped those docs, the work is incomplete.

## Workflow
1. pick a task from `TASKS.md`
2. restate ownership and touched files
3. implement in a small safe increment
4. run the relevant checks
5. update docs
6. hand off clearly

## Non-goals
Do not introduce:
- a web app
- a database-first architecture
- AMC-specific legacy scrapers in v1
- speculative premium features

## Handoff Standard
Every handoff should include:
- what changed
- files touched
- checks run
- risks or follow-ups
- whether protected contracts changed
