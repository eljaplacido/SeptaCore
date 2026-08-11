"""Pins the constitutional guarantees of the NOOA agent kernel.

These tests are the executable form of AGENTS.md Article II: typed state,
deterministic tools as plain methods, generative loops as ellipsis methods
with docstring-derived prompts and typed output contracts.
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


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A miniature repository with a beads ledger."""
    beads = tmp_path / ".beads"
    beads.mkdir()
    issues = [
        {"id": "t-1", "type": "task", "priority": 2, "status": "ready", "title": "medium"},
        {"id": "t-2", "type": "bug", "priority": 0, "status": "ready", "title": "critical"},
        {"id": "t-3", "type": "task", "priority": 1, "status": "closed", "title": "done"},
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
    def test_ready_issues_filters_and_sorts_by_priority(self, repo: Path) -> None:
        agent = TriageAgent(repo_root=repo)
        ready = agent.ready_issues()
        assert [i["id"] for i in ready] == ["t-2", "t-1"]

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
        with pytest.raises(MissingStrategyError):
            agent.plan_task({"id": "t-2"})

    def test_prompt_is_compiled_from_docstrings_and_state(self, repo: Path) -> None:
        plan = TaskPlan(
            bead_id="t-2",
            failing_test_path="tests/test_critical.py",
            steps=("author failing test", "confirm red", "implement", "confirm green"),
            rationale="traces to specs/README.md",
        )
        strategy = StubStrategy(canned=plan)
        agent = TriageAgent(repo_root=repo, strategy=strategy)

        result = agent.plan_task({"id": "t-2"})

        assert result is plan
        call = strategy.calls[0]
        assert call.agent_name == "TriageAgent"
        assert call.method_name == "plan_task"
        # System prompt derives from the class docstring...
        assert "TDD" in call.system_prompt
        # ...task instruction from the method docstring...
        assert "failing" in call.instruction
        # ...arguments and typed state travel with the call...
        assert call.arguments == {"bead": {"id": "t-2"}}
        assert call.state["repo_root"] == repo
        # ...and the output contract is the return annotation.
        assert call.return_type is TaskPlan

    def test_generative_methods_require_docstrings(self) -> None:
        with pytest.raises(TypeError, match="docstring"):

            class BadAgent(SeptaAgent):  # noqa: F841
                @generative
                def undocumented(self) -> str:
                    ...
