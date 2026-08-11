# ADR-0003: Quality-Drift Detection and DevOps Posture

- **Status:** Accepted
- **Date:** 2026-08-11
- **Provenance:** operator review of drift detection, Git/DevOps workflow,
  language stack, and multi-provider routing
- **Relates to:** ADR-0001 (Level 0/1 adoption), ADR-0002 (plane activation map)

## Context

An external architectural review asserted that SeptaCore already provides
mutation-testing gates, KL-divergence drift monitoring, a Tool Output
Intelligence Network, Firecracker sandboxing, an OPA Guardian gateway, and a
Cynefin routing plane. **It does not.** Those are blueprint specifications
for Levels 2-4. Conflating specified with built is the exact failure ADR-0001
was written to prevent, so this ADR states the boundary explicitly and
records each mechanism with its activation trigger.

## The load-bearing observation

Every drift-detection mechanism in the blueprint monitors a subsystem that
does not yet exist:

- **TOIN** (Plane 5) measures how often `headroom_retrieve` recovers
  over-compressed context. There is no compression layer, so the retrieval
  rate is undefined.
- **KL-divergence monitoring** (Plane 7) measures drift in routing and
  memory-retrieval distributions. There is no router and no retrieval tier,
  so there is no distribution to compare against a baseline.

The concern that motivates them — the harness silently trading correctness
for token savings — **cannot arise at Level 1, because nothing optimizes
tokens.** Every prompt is compiled deterministically by `_compile_call` from
a docstring, typed state, and a hard-capped core memory. There is no
summarizer, no eviction policy, and no adaptive budget to go wrong.

The correct Level 1 posture is therefore not to simulate these monitors, but
to make the deterministic gate a quality anchor strong enough that reasoning
degradation shows up as a failing check rather than as silent rot.

## Decision

### Adopted now (Level 1, deterministic, in `scripts/check.py`)

| Anchor | Detects | Mechanism |
| :--- | :--- | :--- |
| Core memory caps | Un-evictable context creeping upward | SPEC-0002, byte cap enforced |
| Repository map freshness | Docs drifting from code | SPEC-0006, regenerate-and-compare |
| Spec-to-test traceability | Requirements silently losing coverage | SPEC-0007, every EARS id referenced |
| TDD Iron Rail | Implementation without specification | Article I, human-verified RED |

These share one property that the statistical monitors lack: they are
**deterministic and cheap**, so they run on every change with no baseline,
no sampling window, and no false-positive budget.

### Deferred, with explicit triggers

| Mechanism | Level | Activation trigger |
| :--- | :--- | :--- |
| Mutation testing on the diff | 3 | The traceability gate passes while a real defect still ships — i.e. assertions exist but are weak. Until then it buys little and costs minutes per run. |
| Headroom compression + CCR + TOIN | 2/3 | Measured token pressure: a generative call truncated, or cost per bead exceeding its value. TOIN activates *with* compression, never before. |
| ~~Cynefin epistemic routing (Plane 4)~~ | — | **Superseded by ADR-0005: REJECTED ON EVIDENCE, not deferred.** The operator built and measured this mechanism twice before SeptaCore existed: 61.2% micro accuracy against a 44.9% baseline, Complex recall 11.8%, Chaotic 0%, 3,672ms latency. The blueprint's 89.5% claim is contradicted by that data. |
| KL-divergence routing/memory drift | 4 | Requires a router and an episodic ledger to produce distributions. Strictly downstream of the two rows above. |
| Guardian gateway (OPA), sandboxing | 3 | Shared ownership, untrusted contributors, or agents with network write access. |
| TLA+ / PlusCal protocol verification | 4 | Concurrent multi-agent handoff. A single sequential agent has no interleavings to check. |

### Git and DevOps posture

Adopted now: trunk-based development on `master`, short-lived branches,
micro-PRs, squash-only merges with automatic branch deletion, Conventional
Commit subjects, a PR template carrying the Article III trail, and CI
running the identical `scripts/check.py` the operator runs locally.

**Resolved (superseding the original limitation).** Branch protection and
rulesets both returned HTTP 403 — *"Upgrade to GitHub Pro or make this
repository public"* — so the controls were originally recorded as discipline
rather than enforcement. The operator chose to make the repository public,
which unlocks them at no cost. `master` now enforces: mandatory pull
requests, both `check` matrix legs required and strict (branch must be up to
date), linear history, no force pushes, no deletion, and `enforce_admins`
so the owner is bound by the same rules.

The concreteness of the original gap is worth preserving as evidence: while
it was open, an agent squash-merged PR #1 with zero reviews and nothing
stopped it. That is what an unenforced control looks like in practice.

**Residual gap, stated rather than papered over:** required approvals are
zero, because GitHub does not permit self-approval and the project has one
contributor. Pull requests are compulsory and must be green, but independent
review is not yet compelled. Trigger to raise it to 1: a second human
contributor, or any agent obtaining write credentials.

Deferred: `gh-aw` agentic workflows, `gh-proxy`, CODEOWNERS-based review
routing, and least-privilege split of agent jobs — all Level 3, triggered by
a second contributor or by any agent gaining write credentials.

### Language stack

**Superseded by ADR-0004,** which replaces this paragraph's prose with a
binding per-plane contract: language, the seam it plugs into, and its
activation trigger. ADR-0004 also corrects two things stated loosely here —
an MCP server for this repository belongs in Python rather than TypeScript
because it would wrap tested Python domain objects, and the simplicity
heuristic invoked below is Article VIII, not Article VII.

The conclusion is unchanged: Python for the agent and cognitive layer
(Plane 2), Markdown for the constitutional layer (Plane 1), YAML for CI is
the entire justified stack today.

## Consequences

The harness stays honest about its own maturity. Anyone reading the
repository can distinguish what is enforced from what is planned, and each
deferred mechanism has a named, observable trigger rather than a vague
"when we need it". Promotion remains evidence-gated per ADR-0002.
