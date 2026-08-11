# history/ — Ephemeral Planning Artifact Directory

All machine-generated planning artifacts land here and **only** here:
intermediate architectures, codebase summaries, integration strategies,
scratch plans, and session working notes.

Rules (enforced by `AGENTS.md`):

1. Agents MUST NOT write planning artifacts to the repository root.
2. Contents are `.gitignore`d — this directory preserves the archeological
   record of agent decision-making locally without polluting version control.
3. Durable decisions graduate out of here: into `specs/` (requirements),
   `specs/adr/` (decision records), or `.beads/issues.jsonl` (work items).

Naming convention: `YYYY-MM-DD_<task-slug>_<artifact-type>.md`
(e.g. `2026-08-11_bootstrap_plan.md`).
