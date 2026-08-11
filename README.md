# SeptaCore

A progressive, harness-agnostic agentic development harness implementing the
[Seven-Plane Blueprint](./Agentic%20Development%20Harness%20Blueprint.md).
Currently at **Harness Maturity Level 0/1** (Minimum Viable Harness) — see
[ADR-0001](./specs/adr/0001-adopt-level-1-mvh.md). The Pi terminal agent is
the default execution shell; all intelligence lives in repository files, so
any shell (OpenCode, Claude Code, Cursor, Prime Agent) can drive it.

## Layout

| Path | Plane | Purpose |
| :--- | :--- | :--- |
| `AGENTS.md` | 1 — Specification | Repository constitution (TDD Iron Rail, NOOA state rules) |
| `specs/`, `specs/adr/` | 1 — Specification | EARS requirements and Architecture Decision Records |
| `.beads/issues.jsonl` | 1 — Specification | Git-bound, dependency-aware local issue ledger |
| `history/` | 1 — Specification | Machine-generated planning artifacts (gitignored) |
| `.pi/skills/` | 2 — Execution | Project-level Open Agent Skills for the Pi shell |
| `src/septacore/agents/` | 2 — Execution | Typed NOOA agent classes |
| `tests/` | 6 — Evaluation | Unit tests (the Iron Rail's red/green oracle) |
| `scripts/check.py` | 6 — Evaluation | Single deterministic verification entry point |

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python scripts/check.py
```

## The one rule that matters

No implementation code before a confirmed failing test. Read `AGENTS.md`
before doing anything else — human or agent.
