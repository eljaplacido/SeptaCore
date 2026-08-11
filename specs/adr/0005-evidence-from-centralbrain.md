# ADR-0005: Promotion Decisions from Already-Measured Evidence

- **Status:** Accepted
- **Date:** 2026-08-11
- **Beads:** septa-52, septa-53, septa-54
- **Supersedes:** ADR-0003's Cynefin row; ADR-0004's Rust pre-commitment
- **Evidence:** `C:\Users\35845\Desktop\centralbrain` — 89 commits, 840 measured
  run rows across 115 result files, by this same operator, ending nine days
  before SeptaCore began

## Context

SeptaCore's entire doctrine is evidence-gated promotion: no plane activates
until measured friction justifies it (ADR-0001, ADR-0002). An external review
sharpened that into a criticism we accepted — that promotion triggers phrased
as *"measured token pressure"* are worthless without instrumentation, because
nothing measures them (septa-38).

The instrumentation exists. It is in another of the operator's repositories,
it predates SeptaCore, and it has already answered several of our open
questions — including one where it **contradicts the blueprint SeptaCore is
built from.**

This ADR fires the triggers that the evidence already settles, so we neither
re-run experiments nor schedule work the evidence refutes.

## Decision 1 — Cynefin epistemic routing: MEASURED NEGATIVE, not deferred

ADR-0003 lists Plane 4 as *"Deferred | Level 2 | trigger: more than one agent
class."* That frames it as untested and pending. **It is neither.**

| Source | Claim about the same mechanism |
| :--- | :--- |
| `Agentic Development Harness Blueprint.md:77` | *"89.5% F1-equivalent router performance across hundreds of labeled epistemic queries"* |
| centralbrain `STATUS-2026-07-03.md:158` | `CARF distilbert \| 61.2% micro \| 50.3% macro recall \| 82.7% operational safety \| 3,672ms mean latency` |
| same, `:149` | *"The earlier 91.4% coding claim was an arithmetic error and is corrected above."* |
| same | Complex recall **11.8% (2/17)**; Chaotic **0% (0/9)**; against a 44.9% simple-3-tier baseline |
| `METHODS-IMPROVEMENTS.md` §3.2 | *"Cynefin routing — already tested here, already negative. This stack **built that** and **measured it**."* |

The mechanism was built twice and measured negative twice in this operator's
own setting. Escalation fired 2 times in 87 cloud-bearing runs, and both were
secret-scanner false positives *after* the tests had already passed.

**Plane 4 is therefore reclassified from Deferred to Rejected-on-evidence.**
Reopening it requires new measurement that beats a simple tier baseline, not
an activation trigger.

### Scope of that rejection — narrower than first written

The measurement kills one specific mechanism: **a static classifier whose
predicted lane deterministically selects a model.** That design fails exactly
where the numbers say it fails — its output *is* the decision, so a 61.2%
classifier yields a 61.2% decision, and Chaotic at 0% means the hardest lane
is never routed correctly at all.

Three uses of Cynefin survive untouched, and the first draft of this ADR
wrongly implied otherwise:

- **Classification as a *prior* to a learning router.** `routekit`
  (`eljaplacido/complexityrouterkit`) is two independent layers: a complexity
  classifier *and* a Thompson-sampling bandit that discovers quality-per-cost
  per tier from recorded outcomes. A bandit that learns from results is
  structurally robust to a mediocre prior — the classifier supplies tiers,
  the outcomes correct the choice. That architecture was never measured here,
  and the CARF result does not transfer to it.
- **Artifact selection and refusal.** `solutionfactory` uses Cynefin to decide
  which artifacts a problem deserves and to *refuse* ambiguous input rather
  than answer it plausibly. A human is in the loop and no model spend depends
  on the label.
- **Cynefin as a human heuristic**, which AGENTS.md Article VIII already
  invokes as the halt-on-Disorder rule.

The rule this ADR actually establishes: **do not let a classifier's output be
the final decision when the classifier's accuracy is the decision's
accuracy.** Use it as a signal that something downstream can correct.

**The blueprint's 89.5% figure is unsourced and contradicted, and must be
annotated as such.** It has already leaked: `EXTERNAL-REVIEW-2026-08-11.md`
cites it back to us as a cost-efficiency strength. An unmeasured number is
now circulating through a review and into our own ADR set — which is exactly
the specified-versus-built conflation ADR-0003 exists to stop, one level up,
at the level of what the source document claims.

## Decision 2 — Withdraw ADR-0004's Rust pre-commitment

ADR-0004 binds Rust to Headroom's `ContentRouter` on the blueprint's
authority. The only measurement of compression in this stack found a
**0.9–1.4% compressible share against a mean 26,171-token context (n=93)**,
plus a live incident in which firing replaced the goal string and the entire
plan with `<<ccr:>>` markers.

Committing a second language and toolchain to a feature whose measured
ceiling is ~1%, and whose only observed failure mode corrupts the contract,
is a scheduled cost with no evidence behind it. **The Rust row becomes
"unjustified on current evidence."**

One boundary must be stated precisely, because it limits how far the null
transfers: centralbrain compressed an argv string *outside* the model's
context, whereas `PiStrategy` composes the prompt in-process where the real
context lives. So the ~1% figure does not settle whether in-context
compression would help SeptaCore. It settles that **we may not pre-commit a
language to it.**

## Decision 3 — SPEC-0005's default is contradicted by measurement

MC-1 sets `opencode-go` / `glm-5`. The measured six-model screen at a 900s
deadline: `glm-5.2` scored 11/12 at $1.1668 shadow cost; `deepseek-v4-pro`
scored **11/12 at $0.5956** — identical accuracy, half the price. Separately,
centralbrain recorded on 2026-07-22 that the `opencode-go/glm-5.2` route
**stalled the full 300s returning 0 tokens on 2 of 2 runs.**

Our configured default is the dearest of three tied leaders, on the gateway
that stalled. This does not change MC-1 by itself — the measurement is on a
different corpus and a newer model revision — but it is now the *only*
evidence we have about our own default, and SPEC-0005 must cite it rather
than continue to read as an unexamined choice.

## Decision 4 — Adopt the run-record schema rather than invent one

septa-38 records that our promotion triggers cannot fire because nothing
measures. centralbrain already defines what a measurement is: per-axis
validity `{outcome, latency, cost}`, harness-fault versus model-failure
discrimination, tool call/error/repeat counts, and a reproducibility manifest
(git commit, dirty flag, SHA-256 of harness and task file, seed).

We adopt that schema verbatim. Inventing a second one would duplicate the
most carefully-earned artifact in the portfolio — earned because *"an audit
once found roughly half the previously published tables unsourced or wrong,"*
after which the standing rule became **"a figure which cannot be recomputed
is a claim, not a measurement."**

Three of its lessons bind us directly:

- **The deadline is a result, not a setting.** Hard corpus: 6/10 at 180s →
  8/10 at 900s. Four of five failures at 900s were budget, not comprehension.
  `GenerativeCall` must stamp deadline, context window, and peak context
  tokens from the first run.
- **Add a power gate to every trigger.** One centralbrain experiment had six
  pairs total, where p<0.05 required six one-way pairs — it could not have
  reached significance under any outcome. Our triggers are thresholds with no
  power requirement, and will generate the same unresolvable results.
- **Build the smallest instrument that answers one pre-registered question.**
  centralbrain's own assessment: 7,835 lines of benchmark against 2,673 lines
  of harness, and 840 run rows yielded about as much decision-useful signal
  as a public 34-run benchmark.

## Consequences

Four planned work items are cancelled or reclassified without a single new
experiment, and the one genuine instrumentation gap gains a schema instead of
a design exercise.

The uncomfortable consequence is methodological, and it is the reason this
ADR exists at all. SeptaCore has spent a day deferring capabilities behind
triggers, while the evidence that settles several of them sat in a sibling
directory. **Evidence-gated promotion is only as good as the search for
existing evidence**, and ours began and ended inside this repository. Before
any future trigger is written, the operator's own prior work is now a
required place to look.
