---
name: tdd-loop
description: Enforce the TDD Iron Rail - author a failing test, prove red, implement minimally, prove green, then refactor. Applies to every change of functional code.
---

# TDD Iron Rail workflow

Constitutional basis: AGENTS.md, Article I. This skill is triggered by any
build/implement/fix intent. It may never be skipped or reordered.

## Preconditions

1. The behavior is specified: locate the requirement in `specs/` (EARS id)
   and the work item in `.beads/issues.jsonl`. If either is missing, stop
   and create them first (Article III).
2. The suite is currently green: run `python scripts/check.py`. If it is
   red for unrelated reasons, halt and triage before starting new work.

## Loop

1. **RED** — Author a failing test under `tests/` that encodes the EARS
   requirement. Run `python scripts/check.py` and confirm it fails *for the
   expected reason* (read the assertion error; an import error or typo does
   not count as a valid red). Write interface stubs whose bodies raise
   `NotImplementedError` first, so the red comes from behaviour rather than
   from a collection error, and add imports only when they are used, so the
   lint stage does not mask the test stage.
2. **GREEN** — Write the minimum implementation to pass. Run the checks and
   confirm exit code 0.
3. **REFACTOR** — Improve structure only under green, with no behavior
   change. Re-run checks after every refactoring step.

## Postconditions

- Close the bead with `python -m septacore.beads close <id>`; never edit
  `.beads/issues.jsonl` by hand. Log discovered follow-up work with
  `python -m septacore.beads create --provenance <parent-id> ...`.
- If the change added, removed, or renamed a module or spec, regenerate the
  repository map: `python -m septacore.repomap --write`.
- Report the actual check output (never claim green without running it).

## Forbidden

- Implementation before a confirmed red.
- Weakening, skipping, or deleting tests to reach green.
- Tests without behavioral assertions (coverage theater).
