"""Pins the constitutional guarantees of the NOOA agent kernel.

These tests are the executable form of AGENTS.md Article II: typed state,
deterministic tools as plain methods, generative loops as ellipsis methods
with docstring-derived prompts and typed output contracts.

TriageAgent's ready-work behavior follows SPEC-0001 BL-8: work is sourced
through the dependency-aware BeadsLedger.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from septacore.agents import (
    GenerativeCall,
    MissingStrategyError,
    TaskPlan,
    TriageAgent,
    generative,
)
from septacore.agents.base import SeptaAgent, is_generative
from septacore.beads import Bead
from septacore.memory import CoreMemory


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A miniature repository with a beads ledger."""
    beads = tmp_path / ".beads"
    beads.mkdir()
    issues = [
        {"id": "t-1", "type": "task", "priority": 2, "status": "ready",
         "title": "medium", "deps": []},
        {"id": "t-2", "type": "bug", "priority": 0, "status": "ready",
         "title": "critical", "deps": []},
        {"id": "t-3", "type": "task", "priority": 1, "status": "closed",
         "title": "done", "deps": []},
        {"id": "t-4", "type": "feature", "priority": 1, "status": "ready",
         "title": "blocked by open dep", "deps": ["t-1"]},
        # t-5 exists so priority order and type order DISAGREE. Without it,
        # sorting by bead type happens to produce the same sequence as
        # sorting by priority tier, and a wrong sort key is undetectable.
        {"id": "t-5", "type": "bug", "priority": 3, "status": "ready",
         "title": "low-priority bug", "deps": []},
    ]
    (beads / "issues.jsonl").write_text(
        "\n".join(json.dumps(i) for i in issues), encoding="utf-8"
    )
    return tmp_path


class StubStrategy:
    """Test double for the inference seam: records the compiled call."""

    def __init__(self, canned: object) -> None:
        self.canned = canned
        self.calls: list[GenerativeCall] = []

    def complete(self, call: GenerativeCall) -> object:
        self.calls.append(call)
        return self.canned


class TestDeterministicTools:
    def test_bl8_ready_issues_is_typed_dependency_aware_and_sorted(
        self, repo: Path
    ) -> None:
        agent = TriageAgent(repo_root=repo)
        ready = agent.ready_issues()
        assert all(isinstance(b, Bead) for b in ready)
        # t-4 is excluded: its dep t-1 is ready, not closed (BL-3).
        # BL-2 orders by priority tier alone: t-2 (p0), t-1 (p2), t-5 (p3).
        # Sorting by bead type would give t-2, t-5, t-1 -- bug, bug, task --
        # so this sequence distinguishes the two keys rather than coinciding.
        assert [b.id for b in ready] == ["t-2", "t-1", "t-5"]

    def test_state_is_typed_and_snapshotable(self, repo: Path) -> None:
        agent = TriageAgent(repo_root=repo)
        agent.mark_reviewed("t-2")
        agent.mark_reviewed("t-2")  # idempotent
        state = agent.snapshot_state()
        assert state["repo_root"] == repo
        assert state["reviewed_bead_ids"] == ["t-2"]
        assert "strategy" not in state, "runtime wiring must not leak into state"


class TestGenerativeKernel:
    def test_plan_task_is_registered_as_generative(self, repo: Path) -> None:
        agent = TriageAgent(repo_root=repo)
        assert agent.generative_methods() == ["plan_task"]
        assert is_generative(TriageAgent.plan_task)

    def test_generative_call_without_strategy_fails_loudly(self, repo: Path) -> None:
        agent = TriageAgent(repo_root=repo)
        bead = Bead(id="t-2", type="bug", title="critical")
        with pytest.raises(MissingStrategyError):
            agent.plan_task(bead)

    def test_prompt_is_compiled_from_docstrings_and_state(self, repo: Path) -> None:
        plan = TaskPlan(
            bead_id="t-2",
            failing_test_path="tests/test_critical.py",
            steps=("author failing test", "confirm red", "implement", "confirm green"),
            rationale="traces to specs/README.md",
        )
        strategy = StubStrategy(canned=plan)
        agent = TriageAgent(repo_root=repo, strategy=strategy)
        bead = Bead(id="t-2", type="bug", title="critical")

        result = agent.plan_task(bead)

        assert result is plan
        call = strategy.calls[0]
        assert call.agent_name == "TriageAgent"
        assert call.method_name == "plan_task"
        # System prompt derives from the class docstring...
        assert "TDD" in call.system_prompt
        # ...task instruction from the method docstring...
        assert "failing" in call.instruction
        # ...arguments and typed state travel with the call...
        assert call.arguments == {"bead": bead}
        assert call.state["repo_root"] == repo
        # ...and the output contract is the return annotation.
        assert call.return_type is TaskPlan

    def test_cm6_core_memory_travels_with_every_generative_call(
        self, repo: Path
    ) -> None:
        (repo / "MEMORY.md").write_text("Iron Rail is law.", encoding="utf-8")
        strategy = StubStrategy(canned=None)
        bead = Bead(id="t-2", type="bug", title="critical")

        anchored = TriageAgent(
            repo_root=repo, strategy=strategy, core_memory=CoreMemory(root=repo)
        )
        anchored.plan_task(bead)
        assert "Iron Rail is law." in strategy.calls[0].core_memory
        assert "core_memory" not in anchored.snapshot_state(), "wiring, not state"

        unanchored = TriageAgent(repo_root=repo, strategy=strategy)
        unanchored.plan_task(bead)
        assert strategy.calls[1].core_memory == ""

    def test_generative_methods_require_docstrings(self) -> None:
        with pytest.raises(TypeError, match="docstring"):

            class BadAgent(SeptaAgent):
                @generative
                def undocumented(self) -> str:
                    ...
