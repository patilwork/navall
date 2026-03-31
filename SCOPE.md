# Scope

## In Scope
- Python-based CLI project for ingesting Indian mutual fund NAV history
- AMFI current snapshot ingestion
- AMFI historical daily all-funds ingestion from 15-Dec-2006 onward where parseable
- MFAPI catalog and per-scheme history ingestion for metadata support and validation
- file-based raw landing, staging, curated Parquet outputs, manifests, checkpoints, and reports
- deterministic parsing and normalization of AMFI mixed-content text dumps
- resumable backfill and daily sync workflows
- structured gap reporting for unsupported historical coverage
- agent-oriented documentation for parallel AI execution

## Out of Scope
- web frontend or API service
- database-backed storage as a runtime dependency
- AMC-specific legacy archive scrapers in v1
- automatic OCR/PDF extraction pipelines
- research workflows beyond ingestion and validation
- fund comparison, scorecards, alerts, subscriptions, or premium product surfaces
- production deployment to a cloud environment

## Scope Boundary Rules
- AMFI is authoritative for canonical values when available.
- MFAPI can inform metadata and validation but cannot silently replace AMFI truth.
- Any request that introduces a UI, multi-service backend, or persistent database is out of scope unless explicitly approved.
- Legacy coverage gaps are a valid output. Filling them via AMC-specific connectors is deferred work, not a v1 blocker.
