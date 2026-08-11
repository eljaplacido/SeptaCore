"""Reference agent demonstrating the NOOA pattern end to end.

``TriageAgent`` is the first concrete SeptaCore worker: it sources ready
work from the beads ledger deterministically (SPEC-0001, BL-8) and
delegates planning to a generative loop. Use it as the template for every
future agent class.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from septacore.agents.base import SeptaAgent, generative
from septacore.beads import Bead, BeadsLedger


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
    # KN-10: what the plan depends on being true. A field rather than prose,
    # because prose asking a model to flag uncertainty is advice it may skip
    # and a required field is one the decoder refuses to build without.
    open_questions: tuple[str, ...] = ()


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
    def ledger(self) -> BeadsLedger:
        return BeadsLedger(path=self.repo_root / ".beads" / "issues.jsonl")

    def ready_issues(self) -> list[Bead]:
        """BL-8: dependency-aware ready work, critical priority first."""
        return self.ledger.ready()

    def mark_reviewed(self, bead_id: str) -> None:
        """Record that this session has triaged a bead (typed state update)."""
        if bead_id not in self.reviewed_bead_ids:
            self.reviewed_bead_ids.append(bead_id)

    # --- Generative loops: ellipsis bodies, delegated to the LLM strategy. ---

    @generative
    def plan_task(self, bead: Bead) -> TaskPlan:
        """Produce a TaskPlan for the given bead.

        The plan must honor the TDD Iron Rail: steps[0] authors a failing
        test at failing_test_path, a subsequent step confirms the red state
        via `python scripts/check.py`, and only then may implementation
        steps appear. Keep steps atomic and independently verifiable, and
        state in the rationale which spec in specs/ the plan traces to.

        You cannot read files or run commands: plan from the context you are
        given. That is deliberate (Article II rule 5), and it is why
        open_questions exists.

        Populate open_questions with what this plan depends on being true and
        you could not confirm from the context provided: an interface you
        could not inspect, an ambiguous objective, a decision that is the
        operator's to make. Name the question, not a hedge, and say when an
        answer would change the plan's shape rather than its detail. Do not
        ask to read files — record the unverified assumption as a question
        and plan anyway. An empty list asserts that nothing was assumed, so
        leave it empty only when that is true (AGENTS.md, Article X).
        """
        ...
