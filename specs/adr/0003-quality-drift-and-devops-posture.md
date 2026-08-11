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
| Cynefin epistemic routing (Plane 4) | 2 | More than one agent class with materially different cost/capability needs. Today one agent, one model, chosen by SPEC-0005 configuration. |
| KL-divergence routing/memory drift | 4 | Requires a router and an episodic ledger to produce distributions. Strictly downstream of the two rows above. |
| Guardian gateway (OPA), sandboxing | 3 | Shared ownership, untrusted contributors, or agents with network write access. |
| TLA+ / PlusCal protocol verification | 4 | Concurrent multi-agent handoff. A single sequential agent has no interleavings to check. |

### Git and DevOps posture

Adopted now: trunk-based development on `master`, short-lived branches,
micro-PRs, squash-only merges with automatic branch deletion, Conventional
Commit subjects, a PR template carrying the Article III trail, and CI
running the identical `scripts/check.py` the operator runs locally.

**Known limitation:** GitHub branch protection (required checks, blocked
direct pushes, required review) returns HTTP 403 on a private repository
under the free plan. Until the repository is made public or upgraded, "no
direct pushes to `master`" is a *convention enforced by discipline and CI
visibility, not by the platform.* This is recorded rather than papered over,
because an unenforced control that is believed to be enforced is worse than
a known gap.

Deferred: `gh-aw` agentic workflows, `gh-proxy`, CODEOWNERS-based review
routing, and least-privilege split of agent jobs — all Level 3, triggered by
a second contributor or by any agent gaining write credentials.

### Language stack

Python for the agent and cognitive layer (Plane 2), Markdown for the
constitutional layer (Plane 1), YAML for CI. That is the entire justified
stack today.

TypeScript enters only if we author MCP servers or Pi extensions; Rust only
if a profiler shows the compression transport is the bottleneck — which
presupposes building compression at all; Rego only with the Guardian
gateway; TLA+ only with concurrent agents. Adding a second language to a
~1200-line Python repository would multiply toolchain, CI matrix, and
review surface with no measured benefit, which Article VII forbids.

## Consequences

The harness stays honest about its own maturity. Anyone reading the
repository can distinguish what is enforced from what is planned, and each
deferred mechanism has a named, observable trigger rather than a vague
"when we need it". Promotion remains evidence-gated per ADR-0002.
