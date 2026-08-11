# SPEC-0004: Beads Command Line Interface

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-9
- **Traces to:** SPEC-0001 (ledger semantics), AGENTS.md Article IV
- **Planned by:** `TriageAgent.plan_task` (the first plan this harness produced
  for itself). Deviation from that plan: the CLI is added to the existing
  `septacore/beads.py` module rather than a new `septacore/beads/` package,
  because `python -m` already works for a plain module (see
  `septacore.memory`). The planner had no repository map and so proposed the
  package form.

## Motivation

Every ledger mutation during the Level 1 build required a bespoke inline
Python one-liner. That is measured friction: it is slow, error-prone, and
invisible to shell history in a useful form. A deterministic CLI removes it
for humans and agents alike.

## Requirements (EARS)

- **BC-1 (Ubiquitous):** `python -m septacore.beads` shall expose the
  subcommands `list`, `ready`, `create`, and `close`.
- **BC-2 (Event-driven):** When `ready` is invoked, the CLI shall print the
  dependency-aware ready beads ordered by priority tier, one per line.
- **BC-3 (Event-driven):** When `list` is invoked, the CLI shall print every
  bead with its id, priority, status, and title.
- **BC-4 (Event-driven):** When `create` is invoked with a type, title, and
  provenance, the CLI shall append the bead and print its assigned id.
- **BC-5 (Event-driven):** When `close` is invoked with a bead id, the CLI
  shall set that bead's status to `closed` and report the transition.
- **BC-6 (Unwanted):** If a subcommand violates ledger validation (unknown
  bead, invalid type, unknown dependency), then the CLI shall print the
  error, exit non-zero, and leave the ledger byte-for-byte unmodified.
- **BC-7 (Ubiquitous):** The CLI shall default to `.beads/issues.jsonl`
  beneath the repository root, overridable with `--ledger`.
- **BC-8 (Ubiquitous):** Invoking the module with no subcommand shall print
  usage and exit non-zero.
