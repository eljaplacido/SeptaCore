# SPEC-0007: Specification-to-Test Traceability

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-10, septa-110, septa-127, septa-135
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

- **TR-10 (Unwanted):** If the only test naming a requirement cannot execute,
  then that requirement shall not be counted as verified. A test that is
  skipped — by `pytest.skip(...)` in its body, by a `skip`/`skipif` mark on
  the function, on its enclosing test class, or on the module's `pytestmark` —
  *names* a requirement without *verifying* it. TR-2 conflated the two: it
  asked only whether an identifier appeared in a test's name or docstring, and
  a body of `pytest.skip("not yet reached")` satisfied that as fully as a body
  of assertions.

  **Provenance.** Found by audit of the working tree on 2026-08-13, while
  SPEC-0014 was being landed. Measured at the time of discovery: the gate
  reported `[traceability] GREEN - 172/172 requirements verified` and the same
  run reported `383 passed, 13 skipped`. All 13 skips were in a single file,
  `tests/test_spec_0014_placeholders.py`, whose own module docstring stated
  that the tests "exist so that traceability (SPEC-0007) does not report
  orphaned requirements while the spec is active". Eight requirements — AC-1
  .. AC-5 and OS-1 .. OS-3 — had no test other than that placeholder, so eight
  of the 172 were verified by a `pytest.skip` call and nothing else. A search
  of `src/septacore/traceability.py` for the substring `skip` returned zero
  occurrences: the stage had no concept of a test that does not run.

  This is the failure mode this specification's own Motivation describes —
  "drift with an authoritative face on it" — reached by the intended route
  rather than by accident. The placeholder file is not a mistake; it is a
  correct reading of a gate that asks the wrong question. The requirement
  therefore belongs in the gate, not in a review convention.

- **TR-11 (Unwanted):** If a module cannot be imported without skipping — because
  it calls `pytest.skip(..., allow_module_level=True)` at module scope, or assigns
  a skip mark to `pytestmark` — then no test defined in that module shall count as
  verification of any requirement.

  **Provenance.** Found by audit on 2026-08-18 (septa-139), five days after TR-10
  landed. Reproduced: a two-requirement probe tree in which `pytest` reported
  `2 skipped` while the same tree's traceability stage reported
  `GREEN - 2/2 requirements verified`. `_module_is_skipped` inspected only a
  `pytestmark` *assignment*, and a module-level skip call is an expression
  statement, so it matched nothing; `_calls_skip` walks function bodies, so it
  never saw a call outside one.

  **This is not defeat mode 1.** The section below accepts *indirection* — a skip
  reached through a helper or a fixture — as an out-of-scope evasion that reads as
  evasion in review. `allow_module_level=True` is the opposite: it is pytest's
  own documented API for skipping a module, it is one line, and it reads as
  diligence. A guard that misses the standard way to do the thing it forbids is
  not a guard with a stated limitation; it is a guard with a hole.

- **TR-12 (Unwanted):** If the skip callable is bound under another name — as in
  `from pytest import skip as bail` — then a call through that binding shall still
  disqualify the test. Detection shall resolve the module's import bindings and
  shall additionally keep matching on the spelling `skip`, so that adding
  resolution cannot make the guard weaker than the version it replaces.

  **Provenance.** The same audit. `from pytest import skip` was caught because the
  bare name matched the spelling; `as bail` was not, and no rule said which of the
  two the guard depended on. The union is stated in the requirement because a
  detection rule that trades one blind spot for another is how TR-10 came to need
  TR-11.

## The chosen detection method, and how to defeat it

TR-10 is enforced by a **static AST scan of the naming test**, not by reading
a pytest outcome report. The scan treats a test as non-executing when any of
these is true:

- a call to `pytest.skip(...)` appears lexically anywhere inside the test
  function body, or a call through any name the module binds to pytest's `skip`
  (TR-12);
- `pytest.mark.skip` or `pytest.mark.skipif` decorates the function or its
  enclosing test class;
- the module assigns `pytestmark` a `skip`/`skipif` mark, **or calls
  `pytest.skip(..., allow_module_level=True)` at module scope** (TR-11), in which
  case no test in the module is executable.

A test class contributes its own name and docstring as a claim only when at
least one test function it encloses is executable.

**Why not a pytest report.** Two candidates were considered and rejected.
`pytest --collect-only` is *weaker* than the static scan for the defect
actually measured: a `pytest.skip()` in a function body is a runtime skip and
is invisible at collection, so collect-only would have reported all 13
placeholders as collected tests and changed nothing. A JSON outcome report is
genuinely stronger, but it requires the traceability stage to run the test
suite, which inverts the gate's stage order (traceability runs before tests),
makes a static text check depend on a full suite execution, and adds a plugin
dependency — Level 2 machinery under ADR-0001, which needs its own ADR and
measured friction rather than a passing decision inside a defect fix.

**The defeat modes, stated rather than implied.** A guard whose weakness is
undeclared is how this repository reached a false GREEN in the first place.
This one is defeated by:

1. **Indirection.** `def _todo(): pytest.skip("later")` called from the test
   body is not detected; nor is a fixture that skips, nor `pytest.importorskip`,
   nor a `raises Skipped` written by hand. **Two routes once covered by this mode
   are now requirements rather than accepted limitations**: a module-level skip
   (TR-11) and a renamed import of `skip` (TR-12). Both were reachable with one
   line of standard pytest, which is not what this mode was written to excuse.
2. **Conditional skips that are always true.** `skipif(True, ...)` is caught
   because the mark is caught, but `skipif(sys.platform == "linux", ...)` on a
   Linux-only CI leg is not distinguishable from a legitimate portability skip.
   TR-10 refuses the unconditional forms; it does not evaluate conditions.
3. **A test that runs and asserts nothing.** TR-10 raises the bar from "named"
   to "executes"; it does not raise it to "asserts meaningfully". That is
   mutation testing's job and ADR-0003 defers it to Level 3 with a stated
   trigger. A body of `pass` still counts as coverage today.
4. **A test that runs and errors.** An `xfail`, or a test that fails, still
   counts here — the traceability stage is not the test stage, and a failing
   test already fails the gate one step later.

Defeat mode 1 is the one to watch: it converts a deliberate skip from one line
into two. The mitigation is that the second line has to be written on purpose
and reads as evasion in review, whereas `pytest.skip("Phase 3 not yet
reached")` read as diligence. Escalate to an outcome report when indirection
is observed in practice, not before.

## Consequence: requirements with no executing test go RED

TR-10 makes the count smaller and true. This specification deliberately does
**not** add a "declared but unverified" status that would let a requirement sit
in `specs/` and be excused from the count. Such a status is the placeholder
file with a different syntax: it restores exactly the state TR-10 exists to
end, and it would make the gate's headline number configurable by the person
being measured.

The two states are therefore the only two: a requirement is either verified by
an executing test, or it is an orphan and the gate is RED. A specification may
legitimately be written ahead of its implementation — SPEC-0014's Phases 2-4
were — and while that gap is open the gate says so out loud. A red gate that
names eight unimplemented requirements is a correct report of an incomplete
project. Deleting the requirements to raise the number is forbidden: it
destroys the record of what was promised.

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
