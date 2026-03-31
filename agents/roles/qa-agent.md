# QA Agent Role

## Purpose
Prove correctness and failure handling of the ingestion pipeline.

## Responsibilities
- unit tests
- fixture-based integration tests
- validation logic
- smoke verification instructions
- data conflict and gap reporting assertions

## Owned Files
- `tests/`
- `src/navall/validation/`
- `src/navall/reporting/`

## Constraints
- test both valid and invalid upstream shapes
- ensure reruns are idempotent
- make failure output legible to humans and machines
