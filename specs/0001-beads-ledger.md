# SPEC-0001: Deterministic Beads Ledger

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-2 (this spec), septa-4 (implementation), septa-81
- **Traces to:** ADR-0001 (local Git-bound issue tracking, no external APIs)

## Motivation

Agents must query, create, and update work items programmatically against
`.beads/issues.jsonl` (AGENTS.md, Article IV). The current scaffold can only
read the file, ignores dependencies when computing ready work, and offers no
provenance-tagged write path for discovered work.

## Data model

One JSON object per line. Fields: `id`, `type` (bug|epic|feature|task|chore),
`priority` (0-4), `status` (ready|in_progress|blocked|closed), `title`,
`deps` (list of bead ids), `provenance` (parent task or "bootstrap"),
`created` (ISO date).

## Requirements (EARS)

- **BL-1 (Ubiquitous):** The ledger shall persist work items as one JSON
  object per line in `.beads/issues.jsonl`.
- **BL-2 (Ubiquitous):** The ledger shall expose ready work ordered by
  priority tier ascending (0 = critical first).
- **BL-3 (State-driven):** While a bead has any dependency whose status is
  not `closed`, the ledger shall exclude that bead from ready work.
- **BL-4 (Event-driven):** When an agent logs discovered work, the ledger
  shall append a bead with an auto-assigned sequential id and a mandatory
  provenance tag linking the parent task.
- **BL-5 (Event-driven):** When a bead's status changes, the ledger shall
  persist the transition while preserving all other records.
- **BL-6 (Unwanted):** If a status transition targets an unknown bead or an
  invalid status value, then the ledger shall raise an error and leave the
  file unmodified.
- **BL-7 (Unwanted):** If a created bead references an unknown dependency,
  then the ledger shall raise an error and leave the file unmodified.
- **BL-9 (Unwanted):** If the ledger file does not exist, then every command
  shall report that it could not measure and name the path, never raise
  `FileNotFoundError`. A repository that has not adopted the ledger is a
  normal state, and `septacore init --with-ledger` is the remedy.

- **BL-8 (Ubiquitous):** `TriageAgent` shall source ready work exclusively
  through the ledger, inheriting dependency-aware readiness (supersedes the
  scaffold's status-only filter).
