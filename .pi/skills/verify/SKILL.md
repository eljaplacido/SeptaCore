---
name: verify
description: Verification and review workflow - run the gate, audit a change against the constitution, and triage failures without weakening tests. Triggered by verify, review, check, audit, or debug intents.
---

# Verification and review workflow

Constitutional basis: AGENTS.md, Articles I and III. This skill audits work
that already exists. It never adds features.

## Run the gate first

    python scripts/check.py

Report its real output. The gate has five stages, and each failure means
something specific:

| Stage | Failure means |
| :--- | :--- |
| `lint (ruff)` | Style or a real defect ruff can see statically. |
| `core memory caps` | A manifest is **missing**, or exceeded its cap. Restore a missing manifest — an absent anchor is not an empty one (CM-7). Cut an oversized one; do not raise the cap without an ADR. |
| `repo map freshness` | Modules or specs changed. Run `python -m septacore.repomap --write`. |
| `spec traceability` | `N/M requirements verified` — a requirement has no test. Write the test; never delete the requirement. `unparseable test file: <name>` — that file is malformed (TR-7); fix the file. The spec is not at fault, and no count is printed. |
| `unit tests` | Behavior regressed, or a red state is being correctly reported. |

## Review checklist

1. **Traceability.** Does every changed behavior map to an EARS id and a
   bead? Ask `python -m septacore.beads list`.
2. **Iron Rail evidence.** Was there a confirmed red before the green? The
   commit body should state it. A change with no red state in its history
   is unverified regardless of a passing suite.
3. **Assertion quality.** Does each test assert *behavior*, or merely
   execute code? Coverage theater is forbidden by Article I. The
   traceability gate proves a requirement is referenced, not that its
   assertion is meaningful — that judgement is still yours.
4. **NOOA conformance.** Is all state on typed instance fields? Are
   generative methods free of side effects? Is every `...` body decorated
   with `@generative` and carrying a docstring?
5. **Boundedness.** Did anything un-evictable grow — core memory, the repo
   map, the system prompt? These are injected into every call.

## Triaging a red gate

- Read the actual assertion, not the summary. An import error or collection
  error is not a behavioral red and hides the real state.
- Fix the cause, never the assertion. If a test seems wrong, the
  specification is the arbiter: change `specs/` first, then the test, and
  say so explicitly in the report.
- If the failure is unrelated to current work, log it with
  `python -m septacore.beads create --type bug --priority 0
  --provenance <parent> --title "..."` rather than fixing it in-band
  (Article IV). `--type`, `--provenance` and `--title` are all required;
  the command fails without them.

## Forbidden

- Weakening, skipping, or deleting a test to reach green.
- Raising a cap or removing a gate stage to silence a failure.
- Claiming green without pasting the actual output.
