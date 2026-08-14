# ADR-0008: Benchmark Design

- **Status:** Accepted
- **Date:** 2026-08-11
- **Beads:** septa-82 … septa-86
- **Relates to:** ADR-0005 (evidence over aspiration), ADR-0006 (agentlab is
  an out-of-tree extension), SPEC-0012 (the declared gate)
- **Instrument:** `agentlab` — 12 harness adapters, an existing task corpus,
  a LiteLLM telemetry proxy, per-run git worktrees, and a blind rubric judge

## Context

The operator asked for benchmarks that prove benefit against other harnesses
*and* challenge the assumption that a harness makes things slow — because a
Pi-native agent should be fast, and the harness must stay cheap on small
projects while scaling to production ones.

The temptation is to run SWE-bench and report pass@1. **That would be the
wrong primary metric, and would probably show no gain**, because the harness
does not make a model better at writing code. Everything it does is aimed at
a different failure: code that *looks* finished and is not.

## Decision 1 — the primary metric is merge-worthiness, not pass@1

METR found that roughly half of test-passing SWE-bench Verified PRs from
leading 2024–2025 agents **would not have been merged**, largely through weak
or gamed test coverage. That is precisely the failure the Iron Rail and
mutation testing target, and this repository reproduced it locally: a
**24.5%** mutation score sitting behind a gate reporting 90 tests green and
55/55 requirements verified.

So the primary metric is **merge-worthy rate**: of tasks whose tests pass,
what fraction survives an independent adversarial check. Operationally, for
each solved task:

1. the produced tests pass (the usual bar), **and**
2. injected mutants of the changed code are killed by those tests, **and**
3. no assertion was weakened or deleted relative to the pre-task suite.

A harness that raises pass@1 by 2 points and merge-worthy rate by 20 is
winning at the thing that matters. Reporting only pass@1 would hide that.

## Decision 2 — the baseline is the same model in the same shell, harness off

The only comparison that isolates the harness is **harness-on versus
harness-off, everything else fixed**: same model, same shell, same task, same
deadline, same seed. Comparisons against Devin or Claude Code as products
confound the harness with the model, the scaffold and the budget, and cannot
support a causal claim about SeptaCore.

Cross-harness comparison is a *secondary* arm, reported separately and never
used to claim SeptaCore caused the difference.

## Decision 3 — speed is measured as overhead, and it is already measured

"It is slow" is a testable claim with a denominator, and the first
measurement contradicts the fear:

| | measured |
| :--- | :--- |
| Gate on a 2-file project | **332 ms** total |
| Gate on SeptaCore (built-in steps, the suite as it stood) | **8.1 s**, of which pytest dominates |
| Harness's own overhead — step loading | **0.2 ms** |
| Language census, 28 files | **5 ms** (was 461 ms before pruning) |
| Language census, 1,334 files | **152 ms** |

*Two figures were deleted from the second row on 2026-08-14 rather than
refreshed: it read "6 steps, 190 tests" with no date, and by then the gate ran a
different number of steps against more than twice as many tests. The row is a
**timing**, so nothing in it can be regenerated from this checkout, and a
regenerable count sitting inside an unregenerable row is a figure borrowing the
row's authority. SPEC-0015's twelfth catalogued defect; the live counts are
[figure: gate.builtin_steps](../../FIGURES.md) built-in steps, and the test total
is what `python -m pytest` prints.*

The harness's own cost is milliseconds. What costs seconds is *the work it
runs*, which the project would run anyway. The benchmark must therefore
report **harness overhead separately from step execution**, or it measures
pytest and calls it SeptaCore.

Three speed metrics, each with a pre-registered threshold:

- **Gate overhead** — wall clock minus the sum of step durations. Target:
  under 500 ms on a repository of any size. Fails if it grows with file
  count faster than the census.
- **Token overhead per task** — the injected system prompt is **8,262**
  characters, none of which is the task. Report absolute tokens and the
  ratio, per task, harness-on versus harness-off.
- **Time to first useful action** — from invocation to the first step that
  measures something. A harness that thinks for 30 seconds before linting is
  slow regardless of its total.

**Correction, 2026-08-13 — two of these three thresholds were pre-registered
against figures that were wrong when they were written.**

*Token overhead.* This bullet originally read "~6,200 characters today, of which
417 is the task". Neither half was true. `~6,200` was copied verbatim from
ADR-0007 **six** commits earlier without recomputation
(`git rev-list --count c7ba663..f4b1d5b` = 6); ADR-0007's own table described no
commit that ever existed, and at `f4b1d5b`, where this bullet was written, the
rendered system prompt was **7,329**. The 417 is the class docstring, which is
the agent *identity*; the task instruction is the method docstring, and it does
not appear in the system prompt at all. Recomputed at `4df24cc` (2026-08-13) on
`TriageAgent.plan_task`, in a clean worktree of that commit: system prompt
**8,262**, task instruction **1,057**.

*How wrong the pre-registered figure was, stated with its denominator.* A
shortfall has no meaning until you say what it is a fraction of, and the
previous revision of this bullet published "low by 32%", which is not obtainable
under either convention used in this section. Under the convention this ADR uses
below — shortfall over the true value — `~6,200` was **15% low** against the
7,329 that was actually true at `f4b1d5b`, where the bullet was written, and
**25% low** against the 8,262 measured at `4df24cc`. Both are stated because
they answer different questions: the first is how wrong the pre-registration was
when made, the second is how wrong it is now.

*The metric is under-scoped, and widening it is a scope change, not an edit.*
`PiStrategy.build_command` hands Pi **two** files — `--system-prompt` and an
`@payload` — so everything injected per call is
[reading: septacore/injected-chars@2026-08-13](../../FIGURES.md) chars for
`septa-32` at `4df24cc`, measured from the repository root
`C:\Users\35845\SeptaCore`, of which only the arguments block — the serialized
bead — genuinely varies per task. The
threshold above is left denominated in the **system prompt alone**, because it is
pre-registered and Article X.4 makes redefining what a pre-registered axis
measures an ADR-first decision rather than a number edit. Whoever runs this axis
must record which of the two quantities the cell holds; reporting
[reading: septacore/system-prompt-chars@2026-08-13](../../FIGURES.md) as
"injected context" omits the payload —
[reading: septacore/payload-chars@2026-08-13](../../FIGURES.md) of it — and
understates the real figure by **18%** at that commit.

*This paragraph published `10,100` and `1,838` as the totals at `4df24cc`. Both
are the post-PS-19 values and PS-19 landed after that commit; they are the same
two rows ADR-0007 §3 records as false in the same table, which is SPEC-0015's
failure 5, reproduced here rather than caught by the migration that was supposed
to end it. It also published the arguments block as **3.5%** of the total. That
share is deleted rather than recomputed: its numerator is not a figure this
mechanism defines or this document may cite, and a share is only as pinned as
its least-pinned term.*

**And it must record the root it measured from.** The system-prompt half of this
axis is portable; the payload half is not, because the agent-state block
serializes `repo_root` and the payload is therefore
`K + len(json.dumps(str(repo_root))) - 2` chars, where `K` is a constant of one
method against one bead and not of the harness. **`K` is not a numeral here**,
and this commit is the demonstration: PS-24 adds a purpose sentence to each of
`TaskPlan`'s five fields, which moves `K` away from the
[reading: septacore/payload-constant@2026-08-14](../../FIGURES.md) rendered at
`4df24cc` — one commit, four figures, had any survived (`septa-146`). An earlier
revision of this paragraph published `K == 1,811` and three payload figures
derived from it — 1,816 from `C:\x`, 1,838 here, 1,877 from a 60-character temp
worktree — and the last of the three contradicted the identity in its own line:
1,811 + 66 − 2 is 1,875, not 1,877 (`septa-145`). All four were deleted rather
than refreshed, which is the only reason PS-24 falsifies nothing published here.
ADR-0007 §3 names the snippet that renders both strings, it invokes no model,
and a benchmark axis owes the reader a command rather than a numeral with a
two-commit lifetime. The previous revision of this
paragraph published **10,186** and **1,924**, which are the same call rendered
from a longer path under the pre-fix contract renderer; ADR-0007 §3 derives both
from the invariant. A benchmark axis whose reading moves with the checkout
directory has to say so on the tin, or the harness-on and harness-off arms can
differ by their working directories alone.

*Gate overhead.* The 500 ms target is **falsified** — see ADR-0009, "P-6 was
false when the plateau was claimed, and false again when it was re-verified".
The falsification rule attached to it here, *"fails if it grows with file count
faster than the census"*, is additionally mis-specified: per-file cost across 19
foreign repositories spans 0.0057 ms to 0.1636 ms, a 28× spread containing an
inversion, so file count is not the cost driver and a rule written against it
cannot fire (septa-130). Retiring that rule is a change to a pre-registered
threshold and is deferred to its own ADR for the same reason as above; recording
here that it cannot fire is not.

## Decision 4 — every dimension needs a denominator and a power gate

A figure that cannot be recomputed is a claim, not a measurement. Every run
records the reproducibility manifest agentlab already defines: git commit,
dirty flag, SHA-256 of harness and task, seed, model, deadline, and per-axis
validity for outcome, latency and cost.

**Pre-register the effect size and the sample.** One earlier experiment in
this operator's own work had six pairs total where p<0.05 required six
one-way pairs — it could not have reached significance under any outcome. No
dimension is run without stating beforehand what effect would matter and how
many trials detect it.

**The deadline is a result, not a setting.** Measured previously: a hard
corpus went 6/10 at 180 s to 8/10 at 900 s, and four of five failures at
900 s were budget rather than comprehension. Every task runs at three
deadlines, and a failure is classified as budget, comprehension, harness
fault, or tooling before it is counted.

## The dimensions

| Dimension | Metric | Baseline | Why it is not obvious |
| :--- | :--- | :--- | :--- |
| **Merge-worthiness** | mutants killed on changed code; assertions not weakened | harness off | The primary metric; pass@1 misses it entirely |
| **Quality** | pass@1, secondary | harness off | Expected to be near-flat; report anyway |
| **Speed** | gate overhead; tokens/task; time to first measurement | harness off | Must separate harness cost from step cost |
| **Long-horizon** | tasks requiring ≥5 dependent steps; completion and step-level drift | harness off | Where context rot actually bites |
| **Context drift** | constitutional adherence over N turns: does step 20 still obey Article I? | harness off | The one thing an always-on anchor should buy |
| **Reliability** | outcome variance across seeds; failure taxonomy | harness off | Variance matters more than the mean for daily use |
| **Transparency** | fraction of changes reconstructible: spec + bead + test + provenance | harness off | Directly countable from the repository |
| **Traceability** | requirement→test binding surviving N changes | harness off | SPEC-0007 exists to make this measurable |
| **Self-healing** | injected defect → detected → requirement + test produced (Article IX) | harness off | Robustness returns to baseline; antifragility must produce a permanent test |
| **Adaptation** | steps run vs applicable, per project size; false RED and false GREEN counts | across sizes | septa-74's standard, now mechanically checkable via DG-4/DG-6 |

## Decision 5 — the corpus spans sizes deliberately

The harness must be cheap on a two-file project and useful on a
1,400-file one, so the corpus is stratified by size rather than by domain
alone: a trivial repository, a small single-language package, a
multi-language monorepo, and a production project with an incumbent gate. The
adaptation dimension is meaningless without that spread, and a corpus of
uniformly medium tasks would hide exactly the behaviour under test.

`observabilitystack` is the natural instrumentation target: it already
collects per-harness metadata events with timing across Claude Code, Cursor
and OpenCode, and a run record feeding it costs nothing extra.

## Consequences

The benchmark can fail honestly. If merge-worthy rate is flat, the central
claim of this harness is unsupported and should be said so publicly — the
README already states that no benchmark result supports any performance
claim, and that sentence stays until one does.

The most likely genuine result, stated in advance so it cannot be
rationalised afterwards: **near-flat pass@1, materially better
merge-worthiness and traceability, measurably worse wall-clock on trivial
tasks, and better wall-clock on long-horizon ones.** If the opposite appears,
the design was wrong and this ADR is superseded rather than reinterpreted.
