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

**The queue is not a clock.** When this ADR was written the ledger held 99 beads
with 47 closed. It has held more on every day since, and closing work has not
drained it: the open count is larger now than it was then. Run
`python -m septacore.beads list` for today's; this ADR publishes neither count.

*The two figures in the first clause were published here in the present tense
with no date, and were wrong by 43 and 33 within two days — SPEC-0015's eighth
catalogued defect. Bead counts are deliberately **not** a `FIGURES.md` key: the
ledger moves several times a session, and a gate stage that goes RED on
`beads close` is a stage that gets deleted. Nor are they dated readings, which
is the ninth catalogued defect and was live in this branch stack: the two rows
that stood in `specs/readings.jsonl` were sourced to "the working tree", which
names no state anything can re-render, and both were wrong in the commit that
shipped them. A quantity that may be neither a figure nor a reading is a
quantity this repository does not publish; it names the command instead.* That is Article IX operating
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
| **P-6** | ❌ **FALSE — withdrawn 2026-08-13.** Overhead is bounded by neither a test nor a budget | gate overhead (wall clock minus the sum of step durations) is **871 ms on `flet` and 4,210 ms on `hearthhorizon`** against a 500 ms ceiling; the suite's assertion runs against a fabricated 61-directory `tmp_path` and has never read above 7% of the ceiling it polices. See the section below | septa-113 (to reopen), septa-129, septa-130 |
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

## P-6 was false when the plateau was claimed, and false again when it was re-verified

P-6 says harness overhead stays **under 500 ms at any repository size**. It does
not. It did not on 2026-08-12 when the plateau was claimed, and it did not on
2026-08-12 when the plateau was re-verified after five merges. Nothing regressed
— the claim was never measured at a size where it fails.

`gate.census()` was timed across **19 foreign repositories** on 2026-08-13
(septa-129). On two of them the census **alone** exceeds the entire budget:

| repository | files walked | census alone | vs the 500 ms budget |
| :--- | ---: | ---: | ---: |
| `flet` | 17,032 | **713 ms** | **1.43×** |
| `hearthhorizon` | 87,657 | **2,837 ms** | **5.67×** |

The census is **one term of overhead, not overhead**. It is called once from
`gate.run()`, inside the window `overhead_seconds` measures, and
`shutil.which` — the larger term in the last diagnosis, recorded below — has not
run yet. So P-6 falls *a fortiori* on the census alone; re-measuring the quantity
P-6 actually names confirms it directly. `gate.run()` against three no-op steps,
same machine, 2026-08-13: `GateReport.overhead_seconds` of **871 ms** on `flet`
and **4,210 ms** on `hearthhorizon` — **8.4× the budget before the first step
launches**. No constant-factor tuning of an `os.walk` recovers a factor of eight.

**The number is not reproducible to better than about a quarter, and that is
part of the record.** Census-alone on `hearthhorizon` read 2,837 ms in the
septa-129 run and 4,380 ms in the re-measurement hours later, on the same
machine and the same tree; `flet` moved 713 → 894 ms. Cache state was controlled
in neither. The falsification survives that spread by a wide margin — the
smallest reading is still 5.7× the budget — but nothing here should be quoted to
three digits.

**The cost model behind the criterion was wrong too, and the prediction it made
is recorded because it missed.** Decision 4 below extrapolates from *"5 ms at 28
files and 152 ms at 1,334"*. Taken linearly that predicts **9.9 s** for
`hearthhorizon`'s 87,657 files. Measured: 2,837 ms. The extrapolation
**overpredicted by 3.5×** — by 2.3× against the re-measurement — and it was
wrong in the safe direction, which is luck rather than method. Per-file cost
across the 19 repositories spans **0.0057 ms to 0.1636 ms, a 28× spread
containing an inversion**: `carfdevops` has 9× *fewer* files than `cogniworkv2`
and takes 3× *longer* (1,376 files / 225 ms against 12,984 files / 74 ms; the
inversion reproduced at 217 ms against 92 ms). File count is not the cost
driver, so ADR-0008's falsification rule — *"fails if it grows with file count
faster than the census"* — is denominated in the wrong quantity and can never
fire (septa-130). Directory count fits the five re-measured trees far better
(`carfdevops` walks 1,384 directories to `cogniworkv2`'s 131, which is the whole
inversion), but five trees on one filesystem is no basis for pre-registering a
replacement constant, and doing it from this sample would repeat exactly the
error being corrected.

**Why it was invisible from inside: N = 1, and SeptaCore is one size.** "At any
repository size" was only ever checked at one — 27 directories and 129 files,
where overhead is single-digit milliseconds and the budget is some 60× the
measurement, so no plausible regression could have moved it. Neither foreign
repository P-7 was proved against reached it either, and the highest reading ever
recorded before this, `climatenews` at **461 ms — 92% of the budget** — is
entered in the table below as a pass. A criterion quantified over all sizes
cannot be tested at one size, and a harness governing only its own tree has no
way to notice that.

**septa-113 should be reopened, and its assertion is the reason.** The bead's
title, in full, is *"The overhead ceiling is unbackable as written: StepResult
has no duration and the suite has no gate-overhead assertion"* — the earlier
revision of this paragraph quoted only its trailing clause and presented the
fragment as the whole. It was closed by
`test_dg23_overhead_stays_under_the_budget_on_a_large_repository`
(in `tests/test_declared_gate.py`; the line number it used to carry is gone for
the reason given below), which builds 60 directories of 30 files in
a `tmp_path` and asserts `overhead_seconds < 0.5`. **Replicated exactly, five
times, on 2026-08-13: 21.1, 27.6, 31.4, 32.0 and 34.6 ms — a median of 31 ms,
6% of the budget it exists to police, never closer than a factor of fourteen to
failing.** It is a live assertion and it *can* fail, so it is not dead code; but
it is quantified over "any repository size" and exercised at one fabricated
size, which is the defect. Its "large repository" is **61 directories holding
1,800 files**.

**The previous revision compared that to "`climatenews`'s 574, `council`'s 625
and `hearthhorizon`'s 17,347" — three numbers from two different walks, in the
document that spends two paragraphs forbidding exactly that.** 574 and 17,347
are directories the *census* visits after `IGNORED_DIRS` pruning; 625 was
`council`'s raw `os.walk` total, `.git` and `.venv` included, which the census
never enters. Re-walked both ways on 2026-08-13, one directory counted per walk
step:

| repository | raw `os.walk` | what the census walks |
| :--- | ---: | ---: |
| SeptaCore | 508 dirs / 3,026 files | 27 dirs / 129 files |
| `council` | 626 / 4,206 | 40 / 154 |
| `climatenews` | 7,763 / 78,740 | 574 / 2,564 |
| `flet` | 8,989 / 61,600 | 3,871 / 17,032 |
| `hearthhorizon` | 19,766 / 102,085 | 17,347 / 87,657 |

On the only denominator the census is charged for, the fabricated tree is
**larger** than `council` (61 directories to 40) and larger than this repository
(27), smaller than `climatenews` by 9.4×, and smaller than `hearthhorizon` by
284×. Correcting the comparison does not rescue the assertion; it makes the shape
of its weakness exact rather than rhetorical. "Too small" was never the right
description: its 1,800 files are more than the 129 SeptaCore's census walks or
the 154 `council`'s does, and fewer than `climatenews`'s 2,564. It is
unrepresentative in every property that costs: it grows the axis that costs
least (1,800 files across 61 one-level directories, when directory count fits
the five re-measured trees far better than file count does); it has no `.git` or
`node_modules` to prune, so it never exercises the pruning that is the whole
difference between 78,740 and 2,564 on `climatenews`; it is one directory deep;
and it walks a tree whose metadata cache it warmed by writing it seconds
earlier. Its failure message even prints
`sum(report.census.values())` — files the census *matched* — while the walk pays
for every file it *visits*, and those two are equal only in a synthetic tree
where every file is `.py`. On `cogniworkv2` they differ by 44× (296 matched
against 12,984 walked). What septa-113 delivered was not a weak assertion; it
was an admitted gap converted into a false green, which is worse than the gap.
Closing it a second time should require a test that has been **seen to fail**
against a real repository.

**The lesson is about what the test walks, not about the number.** DG-14 failed
because a unit test constructed the state it was testing. DG-23 fails one step
further out: *a test that constructs the world it is testing cannot notice which
property of that world costs the money.* The only repository-shaped facts are
the ones a fabricated tree does not have.

**What it costs the plateau.** P-6 is withdrawn as a satisfied criterion
(septa-129, septa-130). Decision 4's promise that a *small* project stays small
survives on the measurement — see that decision for the three gate-overhead
figures it now rests on, and for why the census-only number this paragraph used
to quote was never one of them. The
promise that a *large* one is bounded does not, and that was the load-bearing
half for the operator's stated constraint of a large in-flight project. This is
the **second** criterion of twelve to be found false, and the record is now
consistent: both were false in the direction of **green**, both were found from
**outside** — P-5 by an adversarial audit, P-6 by pointing the census at 19
repositories that are not this one — and neither was found by the suite written
to back it.

**The structural finding underneath it.** P-11 says *no step runs unbounded*,
and it is true: `gate.run()` passes `timeout=step.timeout` to every subprocess.
`census(root)` is called once from `gate.run()`'s `GateReport` construction with
no budget, no cap and no could-not-measure path.

*Both locations were cited by line number here — `gate.py:423` and `gate.py:391`
— and both were stale by 2026-08-14, pointing at `442` and `410` respectively.
A line number is a figure with no producer and the shortest half-life of any
figure in this repository, so the citations are now symbols you can `grep` for.
SPEC-0015 FG-1 requires a producer for a published figure and there is no cheap
one for a line number; the answer is not to publish it.* The census is not a step, so P-11 does not reach it — which makes it the
only unbounded operation left in the gate, P-11's own defect one layer out, the
same shape as septa-123 is DG-10's. A corrected P-6 is a ceiling the harness
**enforces**, not one it hopes for.

## The plateau was reached on 2026-08-12, and re-verified after five merges

**Eleven of the twelve hold. P-6 does not, and did not on this date either** —
see the section above. P-7, the capstone, was run for real against both target
repositories rather than argued:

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
| **Measurement and instrumentation** | septa-38, 54, 66, 84*, 86, 89 | The run record decides *future* harness changes. It does not make the harness usable, and ADR-0008's "instrument before stress" governs benchmarking, not adoption. (*P-6 was scoped to need only the overhead assertion, not the full record. That scoping was wrong: the assertion landed, and P-6 is false anyway.) |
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
3. **The ceiling is P-6, and it is currently unenforced.** 332 ms was the whole
   gate on a two-file project; 0.2 ms loads the steps; the census costs 5 ms at
   27 directories and 4,380 ms at 17,347.

   **The half of this that survives measurement is the small-project half**, and
   the previous revision of this item defended it with the wrong quantity. It
   read *"6 ms on SeptaCore, 92 ms on a 13,000-file project"*. The 92 ms is
   `census()` **alone** on `cogniworkv2`, from the septa-129 re-measurement
   recorded above — one term of overhead, quoted as overhead, which is the exact
   conflation the P-6 section spends two paragraphs forbidding. Nothing in this
   repository has ever measured `overhead_seconds` on a 13,000-file tree. That
   defence is withdrawn and replaced with the readings that are actually the
   quantity P-6 names — wall clock minus the sum of step durations:

   | repository | steps run | raw tree † | census walks † | `overhead_seconds` | source |
   | :--- | ---: | ---: | ---: | ---: | :--- |
   | SeptaCore | 6 built-in | 508 dirs / 3,026 files | 27 / 129 | **6–12 ms**, n=17 | P-7 table above (7, 11); two `scripts/check.py` runs 2026-08-13 (8, 12); five `gate.run()` replications the same day (6.3–9.1, median 8.0); later the same day three more `scripts/check.py` runs (7, 7, 7) and five more `gate.run()` replications (6.9, 7.0, 7.2, 7.3, 8.6). 2+2+5+3+5 = 17; lowest 6.3, highest 12 |
   | `council` | 11 declared | 626 dirs / 4,206 files | 40 / 154 | 421 ms → **166 ms** → 211 ms | P-7 table above; tree re-counted 2026-08-13 |
   | `climatenews` | 2 declared | 7,763 dirs / 78,740 files | 574 / 2,564 | 461 ms → **199 ms** | P-7 table above; tree counted 2026-08-13 |

   † Both columns counted 2026-08-13, one directory per `os.walk` step: the raw
   column includes `.git`, `.venv` and `node_modules`; the census column applies
   `IGNORED_DIRS` and is the denominator the census is actually charged for. The
   previous revision said `n=7` for SeptaCore where the sources it cited added to
   nine, and left `climatenews` as "not re-counted" — which is how the sentence
   below came to name the wrong repository as the largest.

   Three real gates, three repositories, every reading under the ceiling. **That
   is the whole of the evidence *from a project's own declared steps*, and not
   the whole overhead record** — the previous revision of this sentence stopped
   at "the whole of the evidence" and so claimed a completeness it does not have.
   `overhead_seconds` has been measured on **five** repositories, not three: the
   three above under their real gates, plus `flet` at **871 ms** and
   `hearthhorizon` at **4,210 ms** under three no-op steps, recorded in the P-6
   section. Those two are the readings that falsify the ceiling, so a sentence
   that enumerates the record and omits them enumerates only the half that
   agrees with it. Note also that `council` carries **three** readings, not one
   — 421 → 166 → 211 ms, all three in the table above — so any single figure
   quoted for it is a citation of one run and must say which.

   Of the three under real gates, the largest tree on which `overhead_seconds`
   has ever been measured is **`climatenews`** — on all four counts above, not
   `council`. The previous revision named `council`'s 4,206 files, having
   compared a raw file total against a census-matched one; on the raw walk
   `climatenews` is 18.7× larger and on the census's own walk 16.6× larger.
   Nothing has been measured between `climatenews` at 574 census-walked
   directories and 199 ms, and `flet` at 3,871 and 871 ms, so that band is
   untested rather than supported — and the census timings say nothing about it:
   re-measured on 2026-08-13, `census(council)` costs 6.6–9.2 ms (median 7.3,
   n=5) — under 5% of council's own 166 ms, so the census is not even the
   dominant term at this size (`shutil.which`, once per step, is — septa-124).
   A census figure can falsify the ceiling *a fortiori* when it alone exceeds
   it, as on `flet` and `hearthhorizon`; it can never confirm it.

   The large-project half does not survive: harness overhead exceeds 500 ms on
   real repositories today (871 ms, 4,210 ms), and it is *not* "a defect with a
   test attached" — the assertion that guards it is live and can fail, but it
   has never read above 35 ms on a 61-directory fabricated tree, so it has never
   been in a position to notice (see the P-6 section above). The
   original wording of this item stated the ceiling in **files**, which the
   measurement retired: a 28× per-file spread containing an inversion means file
   count is not what the walk costs. Nothing in the harness bounds the census —
   the `census(root)` call in `gate.run()` has no budget while every step gets a
   `timeout=step.timeout` — so this is a ceiling the harness hopes for rather
   than enforces (septa-129, septa-130).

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
