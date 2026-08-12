# ADR-0009: The Plateau — Where Harness Development Stops

- **Status:** Accepted
- **Date:** 2026-08-12
- **Beads:** septa-91 … septa-99
- **Relates to:** ADR-0001 (Level 0/1 MVH), ADR-0002 (evidence-gated promotion),
  ADR-0005 (evidence over aspiration), ADR-0006 (single-repository spine),
  ADR-0007 (antifragility as a rule about what to write), ADR-0008 (benchmark
  design)

## Context

The operator's constraint, stated plainly: the harness must become usable on
real projects of very different complexity — a fresh one and a large in-flight
one — **without becoming a permanent project of its own**. Small projects must
not acquire massive overhead. Afterwards, the harness should improve *while*
being used, which is what its antifragility was for.

Two facts make this decidable rather than a matter of taste.

**The queue is not a clock.** 99 beads exist, 47 are closed, and the open count
has risen every day the project has been worked. That is Article IX operating
correctly — every audit converts findings into requirements — but it means
"finished" can never mean "the ledger is empty". A stopping rule based on
remaining work is unreachable by construction.

**Self-audit has run out of yield.** Every high-severity defect this project has
found came from pointing the harness at something that is *not* the harness:

| Defect | Only visible from |
| :--- | :--- |
| Three stages printed GREEN over an empty tree (GT-6) | a directory that is not SeptaCore |
| The gate reported on its own checkout while naming another (PO-4) | a portfolio audit; present in all five projects |
| A stage that linted zero files reported RED (DG-4/DG-5) | a project not shaped like SeptaCore |
| **Steps ran under the harness's interpreter (DG-10)** | a project carrying its own environment |
| **`AGENTS.md` treated as proof the harness is installed (septa-92)** | a project using `AGENTS.md` for another tool |

The last two were measured today, against `archetypeagents/council` and
`climatenews`. Neither is observable from a repository where governor and
governed are the same tree. ADR-0005 already named this the standing failure
mode — *reasoning about the harness from inside the harness* — and it has now
cost the project twice more.

So the plateau is not "we ran out of ideas". It is: **the instrument that
produces valid evidence is a foreign repository, and it is currently unplugged.**

## Decision 1 — The plateau is a property, not a feature count

> **The harness stops being the project when it can govern a repository that is
> not itself, without lying about it.**

Seven exit criteria, each mechanically checkable. Nothing here is a feature
count and nothing is a matter of opinion.

| | Criterion | How it is verified | Bead |
| :--- | :--- | :--- | :--- |
| **P-1** | **One gate.** Every entry point produces the same verdict from the same steps | a test asserts `scripts/check.py` and `septacore check` yield the same `StepResult` set as `gate.run()` for one root | septa-95 |
| **P-2** | **The verdict is about the governed project** — its root *and* its interpreter | DG-4, DG-8, DG-10…DG-13 green | septa-91 ✅ |
| **P-3** | **Installed-ness is never inferred from a shared filename** | `require_governed` keys on an artifact only SeptaCore creates, not `AGENTS.md` | septa-92 |
| **P-4** | **Adoption is one command** that wraps the incumbent gate, never overwrites an existing `AGENTS.md`, and refuses a declaration that would pass vacuously | `septacore init --dry-run` on both target repos, then a run | septa-94 |
| **P-5** | **No confident falsehoods on a foreign repo** | repo map cannot emit invented content and exit 0; marker matching is case-correct; a missing ledger reports NOT MEASURED rather than crashing | septa-79, septa-80, septa-81 |
| **P-6** | **Overhead is bounded by a test, not an aspiration** | gate overhead (wall clock minus the sum of step durations) under 500 ms at any repository size, asserted in the suite | septa-113 |
| **P-7** | **Proof by adoption** | both target repos green under one command, each **wrapping** its own incumbent gate, census naming every language, no false RED and no false GREEN | septa-56, septa-74 |
| **P-8** | **A wrapped gate's exit contract survives the wrapping** | a declared step can map a child's exit codes onto the four states, instead of flattening every non-zero to RED | septa-111 |
| **P-9** | **First contact neither executes nor mutates the repository** | `--dry-run` prints the resolved argv, cwd and interpreter of every applicable step and runs nothing | septa-114, septa-108 |
| **P-10** | **The summary's arithmetic closes** | attempted = ran + not-applicable + could-not-measure, all three printed | septa-115 |
| **P-11** | **No step runs unbounded** | every step carries a wall-clock timeout; a hung suite yields a verdict, not a hang | septa-112 |
| **P-12** | **The honesty rules kill their mutants** | mutation testing scoped to `gate.py` and DG-4…DG-19 plus GT-6 — not the whole codebase. A surviving mutant there is a rule that reads correct and is not | septa-19 (scoped) |

## P-5 did not hold for six commits, and that is recorded here

Between #46 and #48 the plateau's own no-false-GREEN criterion was **false**,
and it was false because of a change made while claiming the plateau.

#46 collapsed the gate's per-step loop into a single `run(root, steps, ...)`
call, to stop the census walking the tree twelve times. `run()` treated an
explicit *steps* list as the caller's own claim and set `declared=True` — and
`gate.main()` always passes one. DG-14's entire branch became unreachable from
the command line, so a built-in gate that ran 1 of 6 steps printed:

```
[check] 1 step(s) ran, 5 not applicable, 0 could not measure
[check] GREEN - all applicable steps passed          exit=0
```

That is verbatim the report SPEC-0012's motivation quotes, live again for six
commits. It was found by an adversarial audit, not by the suite.

**The lesson is about the tests, not the bug.** Every DG-14 test built a
`GateReport` by hand with `declared=False`, or called `run(root)` with no
steps. Neither shape is what the product does. *A unit test that constructs the
state it is testing cannot notice that nothing produces that state* — so the
requirement was traced, mutation-covered, and untrue of the product, and the
mutation catalog killed its DG-14 mutant against tests exercising an
unreachable branch.

This is recorded rather than quietly fixed because "all twelve criteria hold"
is a claim about a moment, and a reader is entitled to know the claim has
already been wrong once. What makes it recoverable is that the criterion was
written down at all: the audit had something specific to test.

## The plateau was reached on 2026-08-12, and re-verified after five merges

All twelve criteria hold. P-7, the capstone, was run for real against both
target repositories rather than argued:

| | `archetypeagents/council` | `climatenews` |
| :--- | :--- | :--- |
| Steps applicable | **11 of 11** | **2 of 2** |
| Ran | 11 | 2 |
| Not applicable / could not measure | 0 / 0 | 0 / 0 |
| Verdict | GREEN, exit 0 | GREEN, exit 0 |
| Its own gate | 11 `uv run` steps transcribed from `Taskfile.yml` | `scripts/verify.sh` + `npm run typecheck`, wrapped |
| Interpreter used | the project's `.venv` | the project's `venv` |
| Step time | 9.9 s | 149.8 s |
| Harness overhead | 166 ms | 461 ms |

Neither project was made to fabricate an artifact. Each got exactly one file,
and each kept its own gate — which is the whole claim SPEC-0012 was written
to support, now demonstrated rather than asserted.

**Re-verified after the five merges that followed** (#46 … #50), because a
plateau claimed once and never re-checked is a claim about the past:

| | re-run | first run |
| :--- | :--- | :--- |
| `council` | 11 of 11, GREEN, overhead 211 ms | 11 of 11, GREEN, 166 ms |
| `climatenews` | 2 of 2, GREEN, overhead **199 ms** | 2 of 2, GREEN, 461 ms |
| SeptaCore | 6 of 6, GREEN, overhead 11 ms | 6 of 6, GREEN, 7 ms |
| Mutation catalog | 16 of 16 killed | 16 of 16 |

Four criteria were also re-checked by direct experiment rather than by reading
the code: three entry points produce one verdict (P-1); a repository carrying
only `AGENTS.md` is refused (P-3); `--dry-run` on a step that writes a file
leaves no file (P-9); and a 60-second step under a 2-second budget returns in
2.3 s as *could not measure* (P-11).

**Three things this run found, recorded rather than smoothed over:**

- **The harness's environment leaks into a governed project.** `uv` warned on
  all eleven council steps that `VIRTUAL_ENV` pointed at SeptaCore's own
  virtualenv. It ignored it and was right to; a less careful tool would not.
  This is DG-10's defect one layer out — PO-4 fixed the working directory,
  DG-10 the interpreter, and the environment is still inherited (septa-123).
- **Overhead was 421 ms of a 500 ms budget** on eleven steps, and the first
  diagnosis — the census being recomputed per step — accounted for only 77 ms
  of it. `shutil.which` was the larger term. Collapsing the per-step loop into
  one call took SeptaCore's own overhead from 35 ms to 7 ms and council's from
  421 ms to 166 ms. The bead was retitled to match the measurement rather than
  the guess (septa-124).
- **The census under-claims on a wrapper.** On climatenews every language is
  marked "no blocking step", because `bash scripts/verify.sh` does not spell
  `python` or `.py` in its argv — although it runs pytest, ruff and mypy. That
  is the safe direction to be wrong in, and it is uninformative; the fix is a
  declared `covers` field rather than substring matching (septa-98).

**P-12 is the quality criterion, and it is here because the other eleven rest
on it.** Every one of them is "true" only as far as the handful of tests
written for it, and this repository's own record shows what that is worth: the
last mutation measurement was **24.5%** with 29 survivors never verified, and
on the day this ADR was written DG-14, DG-15 and DG-16 all had to be added
*even though* DG-4, DG-5 and DG-6 were already bound to tests. "Bound to a
test" has twice failed to mean "correct", in the direction of green.

It is deliberately scoped to the honesty surface rather than the whole
codebase, which keeps it hours rather than the full mutation-gate programme.
Broader quality and all long-horizon measurement stay deferred under
Decision 2: they are statistical claims needing a corpus, seeds and a power
analysis, and they cannot run until the harness works on real repositories —
which is what this plateau delivers. The order is not a dodge; it is the only
non-circular one, and `council` and `climatenews` are two of the four corpus
strata ADR-0008 asks for.

P-2 landed with this ADR. The rest are the whole of harness development.

**Amendment, 2026-08-12 (same day).** P-8 through P-11 were added, and P-6's
bead corrected, after an adversarial audit against the two target repositories
found four criteria missing and one mis-mapped. The corrections are recorded
rather than quietly applied, because the original list was written from the
same inside-the-harness vantage this ADR's Context section identifies as the
standing failure mode — and it made exactly that error:

- **P-6 cited septa-84, which is the wrong bead.** septa-84 is the run-record's
  overhead *reporting* feature. The criterion needs a suite assertion, and
  `StepResult` carries no duration at all, so as originally written P-6 was
  not merely unmet but inexpressible. Re-mapped to septa-113.
- **P-8 is the one that matters most, and its absence was self-inflicted.**
  Measured: a declaration wrapping a child that exits `2` renders
  `[check] RED - verify (exit 2)` and the gate exits 1. So wrapping
  `climatenews`'s `scripts/verify.sh` **flattens the exact four-value contract
  DG-7 was adopted from**. The harness borrowed that contract and then destroys
  it in the one operation — wrapping an incumbent — that P-7 exists to prove.
  It must land before septa-94, or `init` will emit a broken wrapper by
  construction.
- **P-10 and P-11** are small and were simply not thought of: the summary line
  prints `0 step(s) ran, 0 not applicable` for a run that attempted two steps
  (could-not-measure is in neither bucket), and no step carries a timeout at
  any layer, so a hung suite hangs the gate forever — after PS-14, which was a
  nine-minute hang with zero bytes.

Four of the six additions are hours of work, not days, so the plateau moved
outward by less than it appears. That it moved at all is the evidence for
Decision 3.

## Decision 2 — What is explicitly *not* in the plateau

Deferring these is the substance of the decision; without the list, the plateau
is a slogan.

| Group | Beads | Why it waits |
| :--- | :--- | :--- |
| **Measurement and instrumentation** | septa-38, 54, 66, 84*, 86, 89 | The run record decides *future* harness changes. It does not make the harness usable, and ADR-0008's "instrument before stress" governs benchmarking, not adoption. (*P-6 needs only the overhead assertion, not the full record.) |
| **Quality R&D on the harness itself** | septa-19, 23, 32 | The mutation gate measures SeptaCore's own assertion strength. Valuable; not a prerequisite for running a *project's* gate honestly. |
| **Benchmark arms** | septa-82, 83, 85 | They prove the harness is worth its cost. Adoption produces the corpus they need, so this order is not merely acceptable — it is the only one that yields a real corpus. |
| **Plane 1 front half** | septa-57, 60 | Intake and the intent→waves compiler. A specification can be written by hand today; this removes typing, not blindness. |
| **Trigger-gated by design** | septa-39, 41, 58, 63, 65 | Policy seam, episodic ledger, routekit, CARF, security scenarios. Each has a stated trigger that has not fired. Building them early is precisely what ADR-0005 cancelled four capabilities for. |
| **Generative-loop hardening** | septa-34, 35, 69 | Required only if the harness's *own* agents drive the work. Governing a project through its gate does not touch them. |

## Decision 3 — The rule that makes the plateau hold

A plateau with no rule drifts back into harness development within a week.

> **After the plateau, a harness change requires provenance from a governed
> project.** A defect observed while governing real work becomes a requirement
> and a test (Article IX). A defect *imagined* while reading harness source
> becomes a p3 bead and waits for something real to push back.

This adds no machinery. BL-4 already makes provenance mandatory on every bead;
the rule narrows what counts as provenance for post-plateau work, which is
checkable by reading the field and, later, by a gate stage.

**One exception, stated so it cannot be stretched:** a p0 defect in the harness
found by the harness's own gate remains admissible. Otherwise a broken gate
could not be repaired, which is the one loop that must never close.

## Decision 4 — Adoption is subtractive, so a small project stays small

The operator's second constraint — *small projects must not get massive
overhead* — is a design rule, not a hope:

1. **The harness must never require a project to fabricate an artifact to get a
   verdict.** A two-commit repository must not invent `specs/`, `.pi/skills/`
   and two memory manifests before it can get lint and tests. Absent paths make
   a step NOT APPLICABLE (DG-4), never RED.
2. **`init` on a minimal project writes a declaration and nothing else.** The
   specification, memory and skill stages become applicable when the project
   asks for them, not before.
3. **The measured ceiling is P-6.** 332 ms was the whole gate on a two-file
   project; 0.2 ms loads the steps; the census costs 5 ms at 28 files and
   152 ms at 1,334. If harness overhead ever exceeds 500 ms, that is a defect
   with a test attached, not a tolerable regression.

## Decision 5 — One install, many governed repositories

The adoption model is **a single installed harness plus a per-project
declaration**. The harness's source is never copied into a governed project.

Three reasons, none of them aesthetic: ADR-0006 makes the spine one repository
and extensions out-of-tree; ADR-0001's zero-runtime-dependency stance means
there is nothing to vendor *for*; and two copies drift, which is the failure
mode this repository exists to make visible.

**The known risk, recorded rather than discovered later:** an editable install
from the development checkout means every governed project rides whatever
branch that checkout is on. Governing three projects from a mid-edit tree is a
way to produce three inexplicable verdicts. The mitigation is a pinned release,
and the plateau is precisely the point at which pinning becomes possible.

## Consequences

The harness will be **used before it is proven**, and that is a deliberate
inversion of ADR-0008's instinct.

**The strongest argument against this decision**, stated fairly: SeptaCore's own
suite strength is unmeasured. The last measurement was a **24.5% mutation
score**; eight confirmed gaps were closed and twenty-nine survivors remain
unverified. Adopting an unproven harness onto a project the operator needs to
recover is a real risk, and if the harness's honesty rules are themselves weakly
tested, a false GREEN on `climatenews` is worse than no gate at all.

It is accepted for one reason: on a foreign repository the gate's job is to run
**that project's own verification** and report it honestly. That depends on the
honesty rules — DG-4, DG-5, DG-7, DG-8, DG-10…DG-13, GT-6 — every one of which
is now bound to a test, rather than on SeptaCore's mutation score. `climatenews`
already has a better gate than SeptaCore's built-ins, with its own four-value
exit contract; wrapping it borrows its rigour rather than replacing it.

**That defence is weaker than it reads, and the repository's own record is the
counter-evidence.** The audit put it precisely: *the honesty rules the plateau
leans on are the rules that keep failing, and they fail in the direction of
green.* On the day this ADR was written, DG-4, DG-5 and DG-6 were all bound to
tests and still combined to print GREEN over one of `council`'s eleven gates,
which is why DG-14 had to be written; and the gate crashed on `npm` although
PS-11 had already taught that exact lesson about `pi.cmd`, which is why DG-15
and DG-16 had to be written. "Bound to a test" has now twice failed to mean
"correct", in the direction that matters.

The decision stands, with the defence restated honestly: **the honesty rules
are not trustworthy because they are tested — they are trustworthy in
proportion to how many foreign repositories have been pointed at them.** Three
of them were rewritten within hours of meeting two real projects. That is an
argument for adopting sooner, not later, and it is also why P-7 requires a
recorded per-step table rather than a green line.

The failure mode to watch, and the signal that this ADR was wrong: if the first
month of governed use produces defects that a mutation gate would have caught in
the harness itself, then P-6 was the wrong ceiling and septa-19 belonged inside
the plateau. That is a measurable claim, and it supersedes this decision if it
happens.
