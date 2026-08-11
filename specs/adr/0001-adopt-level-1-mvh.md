# ADR-0001: Adopt a Level 0/1 Minimum Viable Harness on the Pi shell

- **Status:** Accepted
- **Date:** 2026-08-11
- **Bead:** septa-1

## Context

SeptaCore implements the Seven-Plane Agnostic Harness Blueprint. The blueprint
mandates progressive scaling: infrastructure complexity may only grow in
response to *measured* operational friction, never speculatively.

## Decision

1. Start strictly at **Level 0/1**: `AGENTS.md` constitution, living specs +
   ADRs, deterministic check script, basic unit tests, local beads issue
   tracking, and a `history/` artifact directory.
2. Use the open-source **Pi terminal agent** as the interchangeable execution
   shell; project skills live under `.pi/skills/`. All intelligence stays in
   repository files so the shell remains swappable (OpenCode, Claude Code,
   Cursor, Prime Agent).
3. Agent definitions follow the **NOOA object-oriented pattern**: typed state
   fields on the class instance, deterministic tools as standard methods,
   generative loops as ellipsis-bodied methods whose prompts derive from
   docstrings. Scaffold lives in `src/septacore/agents/`.

## Consequences

- Explicitly avoided (promotion triggers required first): persistent memory
  databases, vector RAG, multi-agent orchestration, MCP gateways, sandboxing
  fleets, mutation-testing CI gates.
- Promotion to Level 2 requires empirical evidence of failure containment
  (recurring cross-domain maintenance, context rot symptoms) recorded as an
  ADR superseding this one.
