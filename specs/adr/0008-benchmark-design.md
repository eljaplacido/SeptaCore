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
| Gate on SeptaCore (6 steps, 190 tests) | **8.1 s**, of which pytest dominates |
| Harness's own overhead — step loading | **0.2 ms** |
| Language census, 28 files | **5 ms** (was 461 ms before pruning) |
| Language census, 1,334 files | **152 ms** |

The harness's own cost is milliseconds. What costs seconds is *the work it
runs*, which the project would run anyway. The benchmark must therefore
report **harness overhead separately from step execution**, or it measures
pytest and calls it SeptaCore.

Three speed metrics, each with a pre-registered threshold:

- **Gate overhead** — wall clock minus the sum of step durations. Target:
  under 500 ms on a repository of any size. Fails if it grows with file
  count faster than the census.
- **Token overhead per task** — the injected system prompt is ~6,200
  characters today, of which 417 is the task. Report absolute tokens and the
  ratio, per task, harness-on versus harness-off.
- **Time to first useful action** — from invocation to the first step that
  measures something. A harness that thinks for 30 seconds before linting is
  slow regardless of its total.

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
