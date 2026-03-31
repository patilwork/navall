# Release Smoke Checklist

- install dependencies from a clean checkout
- run source health check
- bootstrap schemes from current AMFI snapshot
- run a small historical backfill window
- rerun the same window and confirm idempotency
- run daily sync for a chosen date
- run validation
- generate gap report
- confirm expected files appear under `data/`, `state/`, and `reports/`
