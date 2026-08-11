# SPEC-0007: Specification-to-Test Traceability

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-10
- **Traces to:** ADR-0003 (Level 1 quality anchors), AGENTS.md Article I
  (coverage theater is forbidden), Article III (code traceable to a spec)

## Motivation

Article III requires every change to trace to a specification, and Article I
forbids tests that execute code without asserting behavior. Both were
enforced only by reviewer attention, which is precisely the kind of control
that decays silently as a repository grows.

The failure mode is asymmetric and worth naming. Adding a requirement to
`specs/` costs one line and produces no signal if no test ever encodes it.
The specification then describes behavior nobody verifies, and it reads
exactly like the requirements that *are* verified. That is drift with an
authoritative face on it.

This gate closes the loop deterministically: an EARS identifier that no test
mentions is treated as an unimplemented requirement and fails the build.

It is deliberately a *reference* check, not a strength check. Proving that
an assertion is meaningful is what mutation testing does, and ADR-0003 defers
that to Level 3 with a stated trigger. This gate proves the cheaper and more
fundamental property first: that the requirement is not simply forgotten.

## Requirements (EARS)

- **TR-1 (Ubiquitous):** The gate shall extract every EARS identifier
  declared in `specs/*.md`, where a declaration is a list item of the form
  `- **ID-N (Pattern):**`.
- **TR-2 (Ubiquitous):** The gate shall treat an identifier as covered when
  it appears anywhere under `tests/`, in a test name, docstring, or comment.
  Matching shall be case-insensitive and shall accept the separator forms
  the repository actually uses, so the established convention
  `def test_ps2_...` covers `PS-2` without requiring a redundant docstring
  restating the identifier.
- **TR-3 (Unwanted):** If any declared identifier is unreferenced, then the
  gate shall fail and list each orphan with the specification that declares
  it.
- **TR-4 (Ubiquitous):** The gate shall report the covered count and total,
  so coverage of the specification surface is visible on every run.
- **TR-5 (Ubiquitous):** A match shall not be preceded by an alphanumeric
  character nor followed by a digit, so `BC-1` is never satisfied by an
  occurrence of `BC-10` and `xps2` never satisfies `PS-2`. A plain word
  boundary is insufficient because the conventional form embeds the
  identifier between underscores.
