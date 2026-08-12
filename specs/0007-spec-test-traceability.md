# SPEC-0007: Specification-to-Test Traceability

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-10, septa-110, septa-127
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
- **TR-2 (Ubiquitous):** The gate shall treat an identifier as covered only
  when it appears in the name or docstring of a test function, or in the
  name or docstring of the test class enclosing it. Matching shall be
  case-insensitive and shall accept the separator forms the repository
  actually uses, so the established convention `def test_ps2_...` covers
  `PS-2` without requiring a redundant docstring restating the identifier.

  This is narrower than the original rule, which counted an appearance
  *anywhere* under `tests/`. That rule was measurably too weak: MC-7 was
  reported verified with no test at all, because the identifier occurred
  inside the prose range `MC-1 .. MC-7` in a module docstring. Naming a
  requirement in a test's name or docstring is a claim of coverage;
  incidental text is not.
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
- **TR-6 (Unwanted):** If an identifier appears only in module-level text —
  a module docstring, a module constant, or fixture data — then it shall
  not be treated as covered, because none of those is a test.
- **TR-7 (Ubiquitous):** A test file that cannot be parsed shall fail the
  gate, naming the file. Scoping coverage to test functions requires parsing
  the test module; a file that does not parse must be reported rather than
  silently contributing no references, which would otherwise convert a
  syntax error into a spurious traceability failure elsewhere.

- **TR-8 (Ubiquitous):** Specifications shall be discovered recursively under
  `specs/`, so a project that groups them in subdirectories is not silently
  reported as having none. The repository map already recurses over the same
  directory, so the two disagreed about what a specification is.

- **TR-9 (Unwanted):** If a file under `specs/` or `tests/` cannot be decoded
  as UTF-8, then the gate shall fail naming that file. TR-7 anticipated this
  for a file that does not *parse* and left the file that does not *decode*,
  which raises `UnicodeDecodeError` out of the stage instead — a crash where a
  diagnostic belongs.

  **The guard was then placed below the call that raises.** `main` counted the
  requirements *before* entering the `try`, so the very first read of `specs/`
  bypassed it and a single Latin-1 byte in a specification still produced a
  traceback. A requirement written to turn a crash into a diagnostic is not
  satisfied by a handler the crash never reaches.

## Residual weakness, stated rather than implied

A test docstring that *discusses* another requirement still claims coverage
of it. This was found while implementing TR-6: the test asserting that a
module-level prose range cannot claim coverage named the real identifier in
its own docstring, and thereby claimed it — so the strengthened gate briefly
reported the very requirement it was proving uncovered.

The rule is therefore *narrower* than before but not airtight, and the
boundary is worth naming precisely: **a docstring is a claim.** If a test
names a requirement id, it asserts that it verifies it. Discussing an
identifier without testing it is a false claim, and the fix is to not write
the identifier — as this specification's own test now does.

Making this airtight would mean parsing claims into a structured form (a
marker, a decorator, or a registry) rather than reading prose, which trades
the convention `def test_ps2_...` — currently the only thing agents and
humans have to remember — for machinery. Deferred until a false claim is
observed in practice rather than constructed in a test.
