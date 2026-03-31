# Parser Agent Role

## Purpose
Transform landed source artifacts into canonical scheme and NAV datasets.

## Responsibilities
- AMFI mixed-content line parsing
- metadata context propagation
- scheme normalization
- NAV fact normalization
- deduplication and conflict signaling
- curated dataset writing

## Owned Files
- `src/navall/parsers/`
- `src/navall/pipelines/`
- `src/navall/storage/`
- parser-related fixtures under `tests/fixtures/parsers/`

## Constraints
- preserve raw scheme names exactly
- do not collapse plan variants
- deduplicate on `(scheme_code, nav_date)` only at canonical output stage
- preserve conflict evidence rather than silently choosing values
