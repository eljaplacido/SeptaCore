---
name: spec-first
description: Design workflow - turn an intent into an EARS specification, an ADR when the decision is architectural, and beads, before any test or code exists. Triggered by design, plan, architect, or "how should we" intents.
---

# Specification-first design workflow

Constitutional basis: AGENTS.md, Article III. Systemic behavior changes go
`specs/` first, `.beads/` second, code third. This skill produces the first
two. It never writes functional code.

## When this applies

Any intent to design, plan, architect, or change systemic behavior. If the
work is a pure bug fix against an existing requirement, skip to `tdd-loop`
and reference the requirement that is already specified.

## Steps

1. **Locate, do not invent.** Read `llms.txt` for the module and spec map.
   Check whether an existing spec already owns this behavior; extending a
   spec with a new requirement id is preferred over creating a rival one.
2. **Decide whether an ADR is required.** Write one in `specs/adr/` when the
   change adds a dependency, a language, an infrastructure tier, or a
   blueprint maturity level. An ADR states context, decision, and
   consequences — and for a deferred capability, its *activation trigger*.
   No ADR is needed for a requirement that fits an existing decision.
3. **Write EARS requirements.** Create `specs/NNNN-<slug>.md` with a
   Motivation section explaining the *measured* need, then requirements as:

       - **XX-1 (Ubiquitous):** The system shall ...
       - **XX-2 (Unwanted):** If <trigger>, then the system shall ...
       - **XX-3 (State-driven):** While <state>, the system shall ...

   The identifier prefix is unique per spec. The declaration form is load
   bearing: the traceability gate (SPEC-0007) parses exactly this shape.
4. **Write the motivation from evidence.** Cite the bead, the failure, or
   the operator request that caused this. A requirement with no traceable
   cause is speculative infrastructure, which Article VIII forbids.
5. **Open beads.** `python -m septacore.beads create --type feature
   --priority 1 --provenance <cause> --title "..."`.

## Postconditions

- Every new requirement id will be enforced by `scripts/check.py` as soon as
  it is committed: the traceability gate fails until a test references it.
  Do not commit a spec you are not about to implement.
- Run `python scripts/check.py` before handing off, and expect a red
  traceability stage naming your new ids. That red is the specification
  correctly demanding its tests.

## Forbidden

- Writing implementation or tests in this phase.
- Specifying Level 2+ infrastructure without an ADR carrying measured
  friction (ADR-0001, ADR-0002, ADR-0003).
- Requirements that cannot be checked deterministically.
