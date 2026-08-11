"""Reference agent demonstrating the NOOA pattern end to end.

``TriageAgent`` is the first concrete SeptaCore worker: it reads the local
beads ledger deterministically and delegates planning to a generative loop.
Use it as the template for every future agent class.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from septacore.agents.base import SeptaAgent, generative


@dataclass(frozen=True)
class TaskPlan:
    """Structured output contract for planning loops.

    Generative methods may only return typed values like this one; applying
    the plan to the filesystem is deterministic-tool territory
    (AGENTS.md, Article II, rule 5).
    """

    bead_id: str
    failing_test_path: str
    steps: tuple[str, ...]
    rationale: str


@dataclass
class TriageAgent(SeptaAgent):
    """You are the SeptaCore triage worker.

    You operate under the repository constitution in AGENTS.md. You select
    ready work from the beads ledger, and for each selected bead you produce
    a TDD-Iron-Rail-compliant plan: the plan's first step is always authoring
    a failing test, and no implementation step may precede a confirmed red
    state. You never plan changes that lack a spec in specs/ or a bead in
    .beads/issues.jsonl.
    """

    # --- Typed state: the agent's entire operational state lives here. ---
    repo_root: Path = field(default_factory=Path.cwd)
    max_open_tasks: int = 1
    reviewed_bead_ids: list[str] = field(default_factory=list)

    # --- Deterministic tools: standard methods, no inference involved. ---

    @property
    def beads_path(self) -> Path:
        return self.repo_root / ".beads" / "issues.jsonl"

    def load_issues(self) -> list[dict]:
        """Parse the Git-bound beads ledger into structured records."""
        lines = self.beads_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def ready_issues(self) -> list[dict]:
        """Ready-state work, ordered by priority tier (0 = critical first)."""
        ready = [i for i in self.load_issues() if i.get("status") == "ready"]
        return sorted(ready, key=lambda i: i.get("priority", 4))

    def mark_reviewed(self, bead_id: str) -> None:
        """Record that this session has triaged a bead (typed state update)."""
        if bead_id not in self.reviewed_bead_ids:
            self.reviewed_bead_ids.append(bead_id)

    # --- Generative loops: ellipsis bodies, delegated to the LLM strategy. ---

    @generative
    def plan_task(self, bead: dict) -> TaskPlan:
        """Produce a TaskPlan for the given bead.

        The plan must honor the TDD Iron Rail: steps[0] authors a failing
        test at failing_test_path, a subsequent step confirms the red state
        via `python scripts/check.py`, and only then may implementation
        steps appear. Keep steps atomic and independently verifiable, and
        state in the rationale which spec in specs/ the plan traces to.
        """
        ...
