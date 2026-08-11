# ADR-0002: Plane Activation Map Across Maturity Levels

- **Status:** Accepted
- **Date:** 2026-08-11
- **Provenance:** operator review of blueprint layering (skills / memory / context)
- **Relates to:** ADR-0001 (Level 0/1 adoption)

## Context

The blueprint's adaptive mechanisms (skill refinement, memory tiers, context
compression) activate at different maturity levels. This ADR is the canonical
answer to "what activates when," so the roadmap lives in the repository
rather than in chat history.

## Decision

| Capability | Level | Activation trigger | Pre-built seam in current code |
| :--- | :--- | :--- | :--- |
| Skills as versioned `SKILL.md` artifacts | 0/1 (active) | — | `.pi/skills/` |
| Curated core memory (`MEMORY.md`, `USER.md`, bounded) | 1 (this ADR) | Always-on, cheap | Injected via `GenerativeCall` |
| Warm episodic ledger (DuckDB over Git) | 2 | Measured context rot / recurring cross-domain maintenance | `history/` artifacts + beads provenance |
| Headroom context compression (CCR) | 2/3 | Measured token pressure | `LLMStrategy` seam intercepts every `GenerativeCall` |
| Guardian policy gateway (OPA), sandboxing | 3 | Shared ownership / sensitive data | — |
| Cold semantic memory (hybrid retrieval) | 3/4 | Multi-domain corpus outgrows lexical search | — |
| SRR evaluation chamber, gated skill promotion | 4 | Autonomous long-horizon workflows | Same-gate invariant (below) |

## Invariants that hold at every level

1. **Promotion is evidence-gated, never automatic.** A level transition
   requires documented operational friction recorded in a superseding ADR.
   No background daemon watches repository size.
2. **The same-gate invariant.** Any change — agent-proposed or human-written,
   code or skill or memory manifest — passes the identical deterministic gate
   (`scripts/check.py`) and human review. Later planes automate this
   invariant; they never replace it.
3. **Core memory is bounded.** Manifests are hard-capped and the cap is
   enforced deterministically in the gate, because un-evictable context is
   the most expensive real estate in every prompt.
