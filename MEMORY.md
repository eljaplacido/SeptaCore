# MEMORY.md — Bounded Core Memory (max 4000 chars, enforced by gate)

## Project facts

- SeptaCore: progressive seven-plane agentic harness. Maturity: Level 0/1
  (ADR-0001). Level promotions are evidence-gated via superseding ADR only
  (ADR-0002).
- Execution shell: Pi terminal agent; project skills in `.pi/skills/`.
  Shell is swappable — all intelligence lives in repository files.
- Verification gate: **one** implementation, `septacore.gate` (SPEC-0012).
  `python scripts/check.py`, `septacore check` and `python -m septacore.gate`
  are the same gate; the first two delegate. Steps come from
  `.septacore.json` at the governed root, else six built-ins: ruff,
  core-memory caps, repo-map freshness, spec traceability, skill integrity,
  pytest. Same gate locally and in CI; no CI-only logic.
- Gate honesty rules, all bound to tests: absent `requires` = NOT APPLICABLE
  (never RED); nothing applicable = NOT MEASURED; built-ins that partly fit
  are never GREEN (DG-14); Python steps use the *governed* root's `.venv`,
  never `sys.executable` (DG-10); a step that cannot launch or import is
  could-not-measure, never a crash (DG-12/DG-15). Exit contract: 0 pass,
  1 blocking failed, 2 could not measure, 3 advisory/ratchet regressed.
- `llms.txt` is the generated repository map (SPEC-0006): read it to learn
  real module names. Regenerate with `python -m septacore.repomap --write`
  after adding or renaming a module or spec, or the gate fails.

## Non-negotiable rules (full text in AGENTS.md)

- TDD Iron Rail: confirmed failing test -> minimum implementation ->
  refactor under green. Never weaken a test to pass it.
- NOOA pattern: agents are typed dataclasses in `src/septacore/agents/`;
  state on the instance, deterministic tools as plain methods, generative
  loops as `@generative` ellipsis methods; docstrings are the prompts.
- Spec-first ordering: specs/ + ADR first, `.beads/issues.jsonl` second,
  code third. Every change traces to a spec and a bead.
- Planning artifacts go to `history/`, never the repository root.
- Every EARS id in `specs/` must be claimed by the **name or docstring of a
  test** (SPEC-0007 TR-2). Module docstrings, comments and fixture data
  claim nothing. Writing an id in a test docstring *is* a claim that the
  test verifies it — so do not name an id you are only discussing.
- Trunk-based: short-lived branches, micro-PRs, squash merges, Conventional
  Commit subjects (Article VII). `master` is protected — a direct push is
  rejected by GitHub, so every change goes through a green PR.
- Beads: use `python -m septacore.beads list|ready|create|close` (provenance
  mandatory). Priorities: 0 critical .. 4 backlog.

## Architecture anchors

- `GenerativeCall` is the single payload for all inference; `LLMStrategy`
  is the only seam to a model (future Headroom insertion point).
- Pi invocation (SPEC-0003): prompts travel as files, never argv — a newline
  in any argv value makes Pi exit silently; Pi exits 0 on API errors, so
  trust the JSONL event stream rather than the exit code; and Pi hangs
  forever on an open stdin, so the runner passes `stdin=DEVNULL` (PS-14).
- Core memory (this file + USER.md) is injected into every generative call,
  hard-capped (MEMORY.md 4000, USER.md 2000) **and required to exist**: a
  missing manifest fails the gate, because an absent anchor is
  indistinguishable from an empty one at the prompt (CM-7).
