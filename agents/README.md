# Agents Workspace

This directory makes the repo executable by a team of AI agents without relying on chat history.

## Execution Order
1. `../MASTER_PLAN.md`
2. `../SCOPE.md`
3. `../DONE_CRITERIA.md`
4. `../BLOCKERS.md`
5. this file
6. the role file for your assigned task
7. the relevant checklist
8. the relevant prompt template

## Roles
- `roles/orchestrator.md`
- `roles/source-agent.md`
- `roles/parser-agent.md`
- `roles/qa-agent.md`
- `roles/docs-agent.md`

## Checklists
- `checklists/milestone-gate.md`
- `checklists/schema-review.md`
- `checklists/release-smoke.md`

## Prompts
- `prompts/orchestrator.md`
- `prompts/source-agent.md`
- `prompts/parser-agent.md`
- `prompts/qa-agent.md`
- `prompts/docs-agent.md`

## Handoff Rules
- keep write scopes disjoint whenever possible
- name protected-contract changes explicitly
- update repo docs before ending a work session
- leave the next action obvious
