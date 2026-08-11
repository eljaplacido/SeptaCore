"""Executable form of SPEC-0009 (specs/0009-nooa-kernel.md).

Each test names the EARS requirement it encodes (KN-1 .. KN-9).
Beads: septa-31, septa-20.

The fixtures here exist because the kernel's real defect surface is in the
cases TriageAgent does not exercise: a defaulted generative parameter, a
method with no return annotation, a whitespace-only docstring, and a bound
strategy that is falsy. The mutation probe survived in exactly those gaps.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from septacore.agents.base import (
    GenerativeCall,
    MissingStrategyError,
    SeptaAgent,
    generative,
)
from septacore.memory import CoreMemory


class RecordingStrategy:
    """Inference seam double: records every compiled call."""

    def __init__(self, canned: Any = None) -> None:
        self.canned = canned
        self.calls: list[GenerativeCall] = []

    def complete(self, call: GenerativeCall) -> Any:
        self.calls.append(call)
        return self.canned


class FalsyStrategy(RecordingStrategy):
    """A bound strategy that evaluates falsy (KN-7)."""

    def __len__(self) -> int:
        return 0


@dataclass
class ContractAgent(SeptaAgent):
    """Class docstring: the system prompt derives from this text alone.

    It deliberately shares the word contract with the method docstring, so a
    substring assertion cannot distinguish the two sources.
    """

    label: str = "kernel"
    counters: list[int] = field(default_factory=list)

    @generative
    def summarize(self, subject: str, depth: int = 3) -> str:
        """Method docstring: the task contract carried as the instruction.

        This continuation is indented in source, which makes `inspect.getdoc`
        normalization observable: reading raw `__doc__` instead would leave
        the leading spaces that cleandoc removes.
        """
        ...

    @generative
    def unannotated(self, subject: str):
        """A generative method declaring no return annotation."""
        ...


def call_of(agent: ContractAgent) -> GenerativeCall:
    assert isinstance(agent.strategy, RecordingStrategy)
    return agent.strategy.calls[-1]


class TestPromptDerivation:
    def test_kn1_system_prompt_is_the_class_docstring_exactly(self) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.summarize("anything")
        call = call_of(agent)
        assert call.system_prompt == inspect.getdoc(ContractAgent)
        # The probe's headline survivor: sourcing it from the method docstring
        # kept the whole suite green because both contain shared vocabulary.
        assert call.system_prompt != inspect.getdoc(ContractAgent.summarize)

    def test_kn2_instruction_is_the_method_docstring_exactly(self) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.summarize("anything")
        call = call_of(agent)
        assert call.instruction == inspect.getdoc(ContractAgent.summarize)
        assert call.instruction != inspect.getdoc(ContractAgent)

    def test_kn3_return_annotation_is_the_output_contract(self) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.summarize("anything")
        assert call_of(agent).return_type is str

    def test_kn3_an_unannotated_method_degrades_to_any_not_a_concrete_type(
        self,
    ) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.unannotated("anything")
        assert call_of(agent).return_type is Any

    def test_kn4_defaulted_arguments_travel_on_the_call(self) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.summarize("anything")
        assert call_of(agent).arguments == {"subject": "anything", "depth": 3}

    def test_kn4_explicit_arguments_override_the_defaults(self) -> None:
        agent = ContractAgent(strategy=RecordingStrategy())
        agent.summarize("anything", depth=9)
        assert call_of(agent).arguments == {"subject": "anything", "depth": 9}


class TestFailLoud:
    def test_kn5_absent_docstring_fails_at_class_definition(self) -> None:
        with pytest.raises(TypeError, match="docstring"):

            class NoDoc(SeptaAgent):
                @generative
                def undocumented(self) -> str:
                    ...

    def test_kn5_whitespace_only_docstring_fails_at_class_definition(self) -> None:
        """A blank docstring is a blank prompt; it must fail at import."""
        with pytest.raises(TypeError, match="docstring"):

            class BlankDoc(SeptaAgent):
                @generative
                def blank(self) -> str:
                    """   """
                    ...

    def test_kn6_missing_strategy_is_raised_before_the_prompt_is_compiled(
        self, tmp_path: Path
    ) -> None:
        """The diagnostic must name the actual fault.

        Compiling first means an oversized MEMORY.md masks the real problem
        with a CoreMemoryOverflowError, and prompt work is done for a call
        that cannot proceed.
        """
        (tmp_path / "MEMORY.md").write_text("x" * 4001, encoding="utf-8")
        agent = ContractAgent(core_memory=CoreMemory(root=tmp_path))
        with pytest.raises(MissingStrategyError):
            agent.summarize("anything")

    def test_kn7_a_bound_but_falsy_strategy_is_still_used(self) -> None:
        strategy = FalsyStrategy(canned="ok")
        assert not strategy, "fixture must actually be falsy for this to mean anything"
        agent = ContractAgent(strategy=strategy)
        assert agent.summarize("anything") == "ok"
        assert len(strategy.calls) == 1


class TestStateDiscipline:
    def test_kn8_snapshot_holds_every_typed_field_and_no_wiring(
        self, tmp_path: Path
    ) -> None:
        agent = ContractAgent(
            strategy=RecordingStrategy(),
            core_memory=CoreMemory(root=tmp_path),
            label="audited",
            counters=[1, 2],
        )
        assert agent.snapshot_state() == {"label": "audited", "counters": [1, 2]}

    def test_kn8_wiring_never_reaches_the_compiled_prompt_state(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "MEMORY.md").write_text("anchor text", encoding="utf-8")
        agent = ContractAgent(
            strategy=RecordingStrategy(), core_memory=CoreMemory(root=tmp_path)
        )
        agent.summarize("anything")
        call = call_of(agent)
        for wiring in ("strategy", "core_memory", "repo_map"):
            assert wiring not in call.state
        # It travels only through its own dedicated field (CM-6).
        assert "anchor text" in call.core_memory

    def test_kn9_generative_methods_are_enumerable(self) -> None:
        agent = ContractAgent()
        assert agent.generative_methods() == ["summarize", "unannotated"]


class TestDeclaredUncertainty:
    """KN-10/KN-11: uncertainty is a field of the contract, not a hope.

    Article X requires the harness to declare what it does not know rather
    than answer plausibly. Prose asking a model to flag uncertainty is advice
    it may skip; a field is one the decoder refuses to build without.
    """

    def test_kn10_the_plan_contract_carries_declared_unknowns(self) -> None:
        from dataclasses import fields as dataclass_fields

        from septacore.agents.triage import TaskPlan

        names = {f.name for f in dataclass_fields(TaskPlan)}
        assert "open_questions" in names, (
            "a generative output contract must oblige the model to declare "
            "what would change its answer (KN-10)"
        )

    def test_kn10_unknowns_survive_decoding_into_the_declared_type(self) -> None:
        """The field must be real through the seam, not merely declared."""
        from septacore.agents.triage import TaskPlan
        from septacore.strategies import decode_payload

        plan = decode_payload(
            '{"bead_id": "septa-1", "failing_test_path": "tests/test_x.py",'
            ' "steps": ["author failing test"], "rationale": "traces to SPEC-0001",'
            ' "open_questions": ["Which provider should the default target?"]}',
            TaskPlan,
        )
        assert plan.open_questions == ("Which provider should the default target?",)

    def test_kn10_the_instruction_asks_for_unknowns_not_hedges(self) -> None:
        """The docstring IS the prompt, so the obligation must be in it."""
        import inspect

        from septacore.agents.triage import TriageAgent

        instruction = inspect.getdoc(TriageAgent.plan_task) or ""
        assert "open_questions" in instruction
        assert "Article X" in instruction
