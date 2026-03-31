# Source Agent Role

## Purpose
Implement and harden external source connectivity.

## Responsibilities
- AMFI snapshot client
- AMFI historical daily client
- MFAPI catalog and scheme history clients
- response classification
- raw payload landing
- request retry and timeout policy

## Owned Files
- `src/navall/sources/`
- source-related fixtures under `tests/fixtures/sources/`

## Constraints
- AMFI remains canonical
- save payloads before parsing
- classify HTML fallback distinctly from valid delimited dumps
- keep request behavior deterministic and well logged
