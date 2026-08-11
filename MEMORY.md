# MEMORY.md — Bounded Core Memory (max 4000 chars, enforced by gate)

## Project facts

- SeptaCore: progressive seven-plane agentic harness. Maturity: Level 0/1
  (ADR-0001). Level promotions are evidence-gated via superseding ADR only
  (ADR-0002).
- Execution shell: Pi terminal agent; project skills in `.pi/skills/`.
  Shell is swappable — all intelligence lives in repository files.
- Verification gate: `python scripts/check.py` (ruff, pytest, core-memory
  caps). Same gate locally and in CI; no CI-only logic.

## Non-negotiable rules (full text in AGENTS.md)

- TDD Iron Rail: confirmed failing test -> minimum implementation ->
  refactor under green. Never weaken a test to pass it.
- NOOA pattern: agents are typed dataclasses in `src/septacore/agents/`;
  state on the instance, deterministic tools as plain methods, generative
  loops as `@generative` ellipsis methods; docstrings are the prompts.
- Spec-first ordering: specs/ + ADR first, `.beads/issues.jsonl` second,
  code third. Every change traces to a spec and a bead.
- Planning artifacts go to `history/`, never the repository root.
- Beads: use `python -m septacore.beads list|ready|create|close` (provenance
  mandatory). Priorities: 0 critical .. 4 backlog.

## Architecture anchors

- `GenerativeCall` is the single payload for all inference; `LLMStrategy`
  is the only seam to a model (future Headroom insertion point).
- Pi invocation (SPEC-0003): prompts travel as files, never argv — a newline
  in any argv value makes Pi exit silently, and Pi exits 0 on API errors, so
  trust the JSONL event stream rather than the exit code.
- Core memory (this file + USER.md) is injected into every generative call
  and hard-capped: MEMORY.md 4000 chars, USER.md 2000 chars.
