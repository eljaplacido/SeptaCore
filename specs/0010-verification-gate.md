# SPEC-0010: The Verification Gate and Skill Integrity

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-42, septa-43, septa-95
- **Traces to:** AGENTS.md Article I (the gate is the Iron Rail's only oracle),
  Article VI (skills), ADR-0002 (the same-gate invariant), ADR-0003 (Level 1
  quality anchors)

## Motivation

Two gaps found by the same audit, with the same root cause: **the gate
anchors only what it can compute.**

Across twelve merges in one day, module names (RM-6) and EARS identifiers
(TR-2) never drifted, because a stage recomputes them. Every drift that *was*
found lived in prose no stage reads — a specification describing a fixed
defect as live, a requirement count, a plane label, a stale docstring range.

The two worst instances of that were not accidents of content but of
coverage:

- **`scripts/check.py` had no tests at all.** It is the single control every
  article routes through: Article I's red/green oracle, and the thing CM-5,
  RM-6, RM-7 and TR-3 are all written about. Deleting an entire stage from
  `CHECKS`, or swallowing a non-zero return code, left all 123 tests passing.
  Every quality claim in this repository is downstream of a file nobody
  verified.
- **`.pi/skills/` is the only artifact class no stage reads.** That is
  precisely why the skills rotted while everything else held: two rows of the
  `verify` skill's triage table pointed an agent at the *opposite* of the
  correct action after TR-7 and CM-7 landed, and a `beads create` command in
  the same skill was missing two required flags for weeks. ADR-0002 names the
  same-gate invariant over "code or skill or memory manifest"; for skills it
  was not honoured.

A skill is executable instruction. When it is wrong, an agent does the wrong
thing with full confidence, and it does so at the moment it is already
confused — which is exactly when a triage table is consulted.

## Requirements (EARS)

### The gate itself

- **GT-1 (Ubiquitous):** The gate shall run a declared, ordered sequence of
  stages, printing each stage's name and command before running it, so its
  behaviour is auditable without reading its source.
- **GT-2 (Unwanted):** If any stage exits non-zero, then the gate shall name
  that stage and the code it exited with, shall never report GREEN, and shall
  itself exit non-zero under SPEC-0012's DG-7 contract. It shall **attempt
  every applicable stage** rather than stopping at the first failure.

  This reverses the original wording, and the reversal is a consequence rather
  than a preference. DG-6 and DG-19 require the summary to account for every
  step the gate was given — ran, not applicable, could not measure, summing to
  the total. A gate that stops at the first failure reports "3 ran" out of six
  and calls it a verdict, which is narrowing that hides itself: the same defect
  DG-6 exists to expose, produced by the gate's own control flow.

  The cost is stated rather than discovered later: a red run now costs the sum
  of the applicable stages instead of short-circuiting. That is the price of a
  complete picture in one run, and it is the right trade for an agent loop,
  where a second and third round-trip cost more than the stages do.

- **GT-3 (Ubiquitous):** The **built-in** stages shall cover every
  deterministic anchor the constitution relies on: lint, core-memory
  validation, repository map freshness, specification traceability, skill
  integrity, and the unit tests. Removing an anchor from the sequence shall
  fail the suite, so the gate cannot be quietly narrowed.

  *Built-in*, not *declared*: SPEC-0012 DG-1 hands the step list to the
  governed repository, and SeptaCore cannot pin a foreign `.septacore.json`.
  What it can pin is the list a repository gets when it has declared nothing,
  which is where this anti-narrowing property belongs. DG-9's census and DG-14
  are what cover the declared case.
- **GT-6 (Unwanted):** If a stage measures nothing — no requirements declared,
  no skills discovered, no core-memory content — then it shall report NOT
  MEASURED and fail, never GREEN.

  **A zero denominator is not a pass.** This was invisible from inside this
  repository, because `specs/` and `.pi/skills/` are never empty here, and it
  was found only by pointing the stages at a directory that is not SeptaCore:

  ```
  [traceability] GREEN - 0/0 requirements verified   exit=0
  [skills]       GREEN - 0 skills well-formed        exit=0
  [core-memory]  GREEN - manifests within caps       exit=0   (two empty files)
  ```

  Every one of those is the gate reporting success over an absence. GT-1's
  own motivation — that the gate anchors only what it can compute — condemns
  it: a stage that computed nothing has anchored nothing, and saying GREEN
  asserts the opposite. The rule generalises beyond these three, so every
  future stage shall report a denominator and treat zero as unmeasured.

### The same gate, on the machine that runs it

- **GT-7 (Unwanted):** If the continuous-integration environment does not
  provide an interpreter where the gate resolves one under the governed root,
  then every Python stage reports *could not measure* and CI is red for a
  reason that has nothing to do with the code. CI shall therefore create the
  environment the gate resolves.

  This requirement is a consequence of SPEC-0012 DG-10, and it is the kind of
  consequence that is invisible until it lands. DG-10 stopped the gate from
  using `sys.executable`, which is correct for every governed project and
  quietly false for CI: the workflow ran `pip install -e ".[dev]"` into the
  runner's ambient Python and then invoked the gate, which now looks for
  `<root>/.venv` and finds nothing.

  ADR-0002's same-gate invariant — *humans, CI and agents all see the same
  gate* — survives only if CI is set up the way a developer's checkout is.
  Article VII states the invariant; this requirement is what makes it true
  after DG-10.

### Skill integrity

- **GT-4 (Ubiquitous):** Every directory under `.pi/skills/` shall contain a
  `SKILL.md` whose YAML frontmatter declares `name` and `description`, and
  whose `name` equals its directory name.
- **GT-5 (Unwanted):** If a skill cites a `python -m septacore.<module>`
  command whose module does not exist, or a `python scripts/<file>` that is
  not present, then the gate shall fail naming both the skill and the missing
  target. A skill that instructs an agent to run a command that cannot run is
  worse than no skill, because the agent trusts it.

## Deliberate non-goals

This gate checks that a skill is *well-formed*, not that it is *correct*. No
deterministic check can tell whether a triage table maps a failure to the
right action — that judgement stays with review, exactly as SPEC-0007 keeps
assertion strength outside the traceability gate.

**It also does not check arguments, and that limit is worth stating plainly
because one of the defects in the motivation above escapes it.** The `beads
create` command in the `verify` skill named a module that exists
(`septacore.beads`) with flags that were incomplete. GT-5 resolves the
*target*, not the *invocation*, so it would not have caught that. Validating
flags means either executing the command or reaching into each module's
argument parser, which couples the gate to every module's internals for a
defect class seen once. Recorded as a bead rather than built, per Article
VIII, and noted here so the next reader does not assume more coverage than
exists.

What GT-4 and GT-5 do buy is that a skill naming a module or script which
does not exist — the more common and more silent failure — becomes
impossible to merge.
