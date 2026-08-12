# SPEC-0008: The Mutation Gate

- **Status:** Active
- **Date:** 2026-08-12
- **Beads:** septa-19, septa-32
- **Traces to:** ADR-0009 P-12 (the honesty rules must kill their mutants),
  AGENTS.md Article I (coverage theater is forbidden), Article IX (where the
  fix already exists, the mutant is the red state), SPEC-0012 (the rules under
  test)
- **Numbering:** this identifier was reserved by bead septa-19 before the
  specification existed, which is why SPEC-0009 came first.

## Motivation

Every claim this harness makes rests on its tests, and the last measurement of
whether those tests bind anything was a **24.5% mutation score** — three
quarters of injected defects survived a suite reporting 90 tests green and
55/55 requirements verified.

ADR-0009 leans on that unmeasured foundation explicitly. Its plateau criteria
are properties of the gate, and each is "true" only as far as the handful of
tests written for it. The repository's own record shows what that is worth: on
the day the ADR was written, DG-4, DG-5 and DG-6 were all bound to tests and
still combined to print GREEN over one of a real project's eleven gates —
which is why DG-14 had to be written. The gate then crashed on `npm` although
PS-11 had already taught that exact lesson about `pi.cmd`, which is why DG-15
and DG-16 had to be written.

**"Bound to a test" has twice failed to mean "correct", in the direction of
green.** This specification is how that stops being a matter of hope.

## Decision: a declared catalog, not random generation

Randomly mutating `gate.py` would spend minutes producing mostly *equivalent*
mutants — changes no test could kill because they alter nothing observable —
and SPEC-0009 already records a case where equivalence is interpreter-
dependent, so a survivor list would need adjudication before it meant anything.

A declared catalog inverts that. Each entry is a **hypothesis with a name**:
*"if this rule were implemented the obvious wrong way, would anything notice?"*
It is deterministic, it is fast, it is reviewable in a diff, and every entry
documents an actual failure mode rather than an accident of syntax.

The cost is that the catalog only covers what somebody thought of. That is
stated rather than hidden: MU-5 requires the run to report which requirements
have no mutant at all.

## Requirements (EARS)

- **MU-1 (Ubiquitous):** Each mutant shall declare the requirement it attacks,
  the file it edits, and the exact text it replaces — so a mutant is a claim
  about one rule rather than a diff of unknown scope.

- **MU-2 (Ubiquitous):** The original file shall be restored after every
  mutant, including when the run fails or is interrupted. A mutation harness
  that can leave the tree dirty is a mutation harness nobody runs twice.

- **MU-3 (Ubiquitous):** A mutant shall be run against **the tests that name
  its requirement**, not the whole suite. `test_dg14_*` is the convention
  SPEC-0007 already relies on, so the question the run answers is precise:
  *do this requirement's own tests bind this rule?*

  Running the whole suite would answer a weaker question — whether *anything*
  noticed — and would cost the full suite per mutant, which is how a mutation
  gate becomes something that runs once and then never again.

- **MU-4 (Unwanted):** If a mutant survives, then the run shall fail and name
  the requirement. A surviving mutant is a rule that reads correct and is not,
  and it is worth more attention than a failing test: the rule is in the
  specification, in the code, and in a test, and none of the three is holding.

- **MU-5 (Ubiquitous):** The run shall report the requirements it covered and
  those it did not, so the catalog's own blind spots are visible. A mutation
  score over a catalog that omits half the rules is GT-6's zero denominator
  wearing a percentage.

- **MU-6 (Unwanted):** If a mutant's declared text is not found in the file,
  then the run shall fail naming that mutant. A catalog drifts from the code
  it describes, silently, and a mutant that cannot be applied would otherwise
  be counted as killed.

- **MU-8 (State-driven):** While a mutant is *equivalent* on the running
  platform — the mutated code and the original cannot differ in any observable
  way there — it shall be reported as NOT APPLICABLE rather than survived, and
  a mutant may declare the platforms on which it is killable.

  This is DG-4's applicability doctrine one level up, and it was found the same
  way DG-4's motivating defect was: by running somewhere else. The first CI run
  of this catalog reported 2 of 16 survived on Linux while all 16 died on
  Windows, and both survivors are equivalent rather than untested:

  - **DG-16** — the gap between *resolvable* and *launchable* is created by
    `PATHEXT`. On POSIX, `shutil.which` and a bare-name launch agree, so
    executing the resolved path is unobservable and no test can kill the
    mutant.
  - **PO-14** — case-insensitive marker matching requires a case-insensitive
    filesystem. On a case-sensitive one, comparing against the name on disk and
    asking `exists()` are the same question.

  SPEC-0009 records exactly this shape for KN-2 and KN-5 across interpreters,
  and septa-32 predicted it for this gate: *"a single-interpreter mutation
  score produces false survivors, and the natural response to a false survivor
  — deleting the code it lands on — removes a guarantee on the other
  interpreter."* An equivalent mutant is not evidence of a weak test, and
  treating it as one would delete a Windows guarantee to make a Linux run
  green.

- **MU-7 (Ubiquitous):** The mutation run shall be a separate command rather
  than a stage of the default gate, and shall be runnable on demand and in CI.

  This is a concession to DG-20's lesson, applied to people instead of
  processes: a check that adds minutes to every local run gets bypassed, and a
  bypassed check protects nothing. The plateau criterion is that the honesty
  rules kill their mutants — not that the proof is recomputed on every commit.

## Deliberate non-goals

This does not measure a mutation score for the repository. It measures whether
a specific, named set of rules — the ones the plateau rests on — are bound by
their own tests. A whole-codebase score is the larger programme ADR-0009 defers
under Decision 2, and it needs the run record and a corpus that adoption
produces.

It also cannot prove a rule is *right*, only that changing it breaks
something. A rule that is wrong in the specification will have a test that
agrees with it and a mutant that dies correctly. That judgement stays with
review, exactly as SPEC-0007 keeps assertion strength outside traceability and
SPEC-0010 keeps correctness outside skill integrity.
