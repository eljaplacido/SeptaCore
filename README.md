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

## Daily use

Install once so the command works from any directory, against any repository:

```powershell
pipx install --editable C:\path\to\SeptaCore
```

Then, from anywhere:

```powershell
septacore ready                 # dependency-aware work, highest priority first
septacore claim septa-12        # take it (ready -> in_progress)
septacore check                 # the one gate: lint, memory, map, traceability, skills, tests
septacore close septa-12
```

Every subcommand accepts `--repo`, in either position, so one installed
harness governs many projects:

```powershell
septacore check --repo C:\path\to\another-project
```

The governed repository is printed before anything runs, and a tree carrying
none of the harness's artifacts reports `NOT MEASURED` rather than a green it
did not earn.

### In an agent shell

Every shell reads the same constitution; none of it is shell-specific.

| Shell | Entry point | Notes |
| :--- | :--- | :--- |
| **Pi** | `AGENTS.md` (auto-discovered) | The default. `pi` in the repository root |
| **Claude Code** | `CLAUDE.md` → `AGENTS.md` | `/check`, `/ready`, `/verify` slash commands |
| **Cursor** | `.cursor/rules/septacore.mdc` | Always applied |
| **OpenCode** | `AGENTS.md` | |

The pointer files deliberately restate nothing from `AGENTS.md`. Two copies
drift, and this repository exists to make that kind of drift visible.

### Provider

Provider and model are configuration, not source (SPEC-0005). The default is
`opencode-go` / `glm-5`; override with `SEPTACORE_PROVIDER` and
`SEPTACORE_MODEL`. The credential preflight names the exact environment
variable it needs rather than failing inside the provider.

## The one rule that matters

No implementation code before a confirmed failing test. Read `AGENTS.md`
before doing anything else — human or agent.
