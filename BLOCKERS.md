# Blockers

Escalate to a human only when one of these conditions is true:

## True blockers
- AMFI and MFAPI both become unavailable for a sustained period and no offline fixtures are available to continue safely
- a source changes shape so drastically that canonical contract decisions become ambiguous and cannot be grounded from observed payloads
- the repo needs credentials, paid datasets, or a licensed source to satisfy a newly requested requirement
- the user asks for a materially larger scope than `SCOPE.md` permits
- two protected contracts need incompatible changes and the correct choice cannot be justified from docs and observed source behavior
- filesystem, package, or environment constraints prevent local execution and cannot be resolved with standard tooling

## Not blockers
- incomplete pre-2006 coverage from AMFI historical bulk endpoint
- missing AMC-specific connectors in v1
- non-trading day responses
- MFAPI disagreeing with AMFI on data that AMFI already supplies
- temporary parse failures that can be isolated to gap records or validation output

## Escalation format
When escalation is required, record:
- the blocker
- why it meets the threshold
- what was attempted
- the smallest decision or input required from the human

Then update `PROGRESS.md` and `TASKS.md` before asking.
