"""Executable form of SPEC-0003 (specs/0003-pi-strategy.md).

Each test names the EARS requirement it encodes (PS-1 .. PS-10). No network
access and no token spend: the subprocess is replaced by a fake runner
(PS-10). The error fixture is a real Pi event stream captured from this
machine during a credit-exhaustion failure.

Bead: septa-6.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from dataclasses import fields as dataclasses_fields
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Any, Literal, Optional, TypedDict, TypeVar, Union

import pytest

from septacore import strategies
from septacore.agents.base import GenerativeCall
from septacore.agents.triage import TaskPlan
from septacore.strategies import (
    MissingCredentialError,
    PiDecodeError,
    PiInvocationError,
    PiStrategy,
    RunnerResult,
    UnsupportedAnnotationError,
    decode_payload,
    describe_type,
    extract_assistant_text,
    resolve_executable,
)

PLAN_JSON = {
    "bead_id": "septa-9",
    "failing_test_path": "tests/test_thing.py",
    "steps": ["author failing test", "confirm red", "implement", "confirm green"],
    "rationale": "traces to SPEC-0003",
}


# The measured live violation: a model emitted `steps` as a list of objects
# with these keys, and the decoder built a TaskPlan out of it (PS-15 provenance).
LIVE_MISTYPED_STEPS = [
    {"name": "Implement test for negative rate", "action": "write", "from_wd": "."},
    {"name": "Confirm red", "action": "run", "from_wd": "."},
]


@dataclass(frozen=True)
class Numbers:
    """A contract with numeric leaves; TaskPlan has none to test against."""

    count: int
    ratio: float


@dataclass(frozen=True)
class Inner:
    """A nested dataclass, rendered by name rather than expanded (PS-21)."""

    label: str


@dataclass(frozen=True)
class Outer:
    """A contract with a dataclass leaf; TaskPlan has none to test against."""

    inner: Inner



class Color(Enum):
    """An enum leaf: the members are the contract, the class name is not."""

    RED = "red"
    BLUE = "blue"


@dataclass(frozen=True)
class Node:
    """Self-referential: rendering this must terminate."""

    label: str
    # The forward reference is the fixture: at class-creation time `Node`
    # does not exist yet, which is what makes the annotation self-referential.
    child: "Node | None" = None  # noqa: UP037


class Level(Enum):
    """An int-valued enum: the case the str-valued one above cannot reach.

    `Enum.__call__` resolves through a dict keyed by member value, and
    `hash(True) == hash(1)` with `True == 1`, so a contract rendered
    `0 | 1 | 2` returned a member for a payload of `true` and one of `false`.
    Both booleans are members' twins here, so both discriminate.
    """

    OFF = 0
    LOW = 1
    HIGH = 2


class Compound(Enum):
    """An enum whose members are not JSON scalars, so nothing can satisfy it.

    Rendered by `repr` as `(1, 2) | (3, 4)` -- a Python tuple shown to a model
    as a JSON contract -- and then rejected for every payload that can be
    written, because a JSON array decodes to a `list` and no `list` is a
    member value. Divergent in both directions at once.
    """

    PAIR = (1, 2)
    OTHER = (3, 4)


@dataclass(frozen=True)
class ContractCase:
    """One annotation walked through the renderer and the decoder alike.

    `rendered` is what the model must be shown. `accepted` are payloads the
    annotation admits and the decoder must therefore build; `rejected` are
    payloads it forbids and the decoder must therefore refuse. One corpus
    feeds both directions so the prompt and the enforcer cannot drift apart.
    """

    annotation: Any
    rendered: str
    accepted: tuple[Any, ...] = ()
    rejected: tuple[Any, ...] = ()


CONTRACT_CORPUS: tuple[ContractCase, ...] = (
    # The production annotation (TriageAgent.plan_task -> TaskPlan.steps).
    ContractCase(tuple[str, ...], "tuple[str, ...]",
                 accepted=([], ["a", "b"]), rejected=(["a", 1], "ab", {"a": "b"}, 5)),
    ContractCase(tuple[str, int], "tuple[str, int]",
                 accepted=(["a", 1],), rejected=(["a", "b"], ["a"], ["a", 1, 2])),
    ContractCase(list[str], "list[str]", accepted=(["a"],), rejected=([1], "a")),
    ContractCase(list[list[int]], "list[list[int]]",
                 accepted=([[1, 2]],), rejected=([1], [["a"]], [[True]])),
    ContractCase(dict[str, int], "dict[str, int]",
                 accepted=({"a": 1},), rejected=({"a": "b"}, {"a": True}, ["a"])),
    ContractCase(dict[str, list[int]], "dict[str, list[int]]",
                 accepted=({"a": [1]},), rejected=({"a": 1},)),
    ContractCase(set[str], "set[str]", accepted=(["a"],), rejected=([1], "a")),
    # PS-20 names an Enum among the element types a set admits, and nothing
    # reached that clause: a mutant declaring an Enum unhashable survived.
    ContractCase(set[Color], "set['red' | 'blue']",
                 accepted=(["red", "red"],), rejected=(["green"], "red")),
    ContractCase(Sequence[str], "Sequence[str]", accepted=(["a"],), rejected=([1], "a")),
    ContractCase(tuple[Inner, ...], "tuple[Inner, ...]",
                 accepted=([{"label": "x"}],), rejected=(["x"], [{"label": 5}])),
    ContractCase(Optional[Inner], "Inner | null",  # noqa: UP045 (spelling under test)
                 accepted=(None, {"label": "x"}), rejected=(12345, {"label": 5})),
    ContractCase(Optional[str], "str | null",  # noqa: UP045 (spelling under test)
                 accepted=("a", None), rejected=(12345,)),
    ContractCase(Union[str, int, None], "str | int | null",  # noqa: UP007 (ditto)
                 accepted=("a", 5, None), rejected=(True, 1.5)),
    ContractCase(Literal["yes", "no"], "'yes' | 'no'",
                 accepted=("yes",), rejected=("maybe", 1)),
    # A3: a Literal over mixed member types, in both bool/int directions. An
    # int member must not admit `true`, and a bool member must not admit `1`.
    ContractCase(Literal["yes", 1], "'yes' | 1",
                 accepted=("yes", 1), rejected=(True, 0, "1", 2)),
    ContractCase(Literal[True, "on"], "True | 'on'",
                 accepted=(True, "on"), rejected=(1, 0, False, "off")),
    ContractCase(Color, "'red' | 'blue'", accepted=("red",), rejected=("green", 1)),
    # A1/A3: the int-valued Enum. `true` and `false` are the members' twins
    # under Python's equality, and the rendered contract admits neither.
    ContractCase(Level, "0 | 1 | 2",
                 accepted=(0, 1, 2), rejected=(True, False, 3, "1", None)),
    ContractCase(str, "str", accepted=("a",), rejected=(1, None)),
    ContractCase(int, "int", accepted=(1, 3.0), rejected=(True, "1", 3.5)),
    ContractCase(float, "float", accepted=(1.5, 2), rejected=(True, "1")),
    ContractCase(bool, "bool", accepted=(True,), rejected=(1, "true")),
    ContractCase(tuple, "tuple", accepted=(["a", 1],), rejected=("a", {"a": 1})),
    ContractCase(list, "list", accepted=(["a", 1],), rejected=("a", {"a": 1})),
    # A3's audit: the bare collection forms, each with its own payload domain.
    ContractCase(set, "set", accepted=(["a", 1],), rejected=("a", {"a": 1})),
    ContractCase(frozenset, "frozenset", accepted=(["a"],), rejected=("a", 1)),
    ContractCase(dict, "dict", accepted=({"a": 1},), rejected=(["a"], "a")),
    ContractCase(None, "null", accepted=(None,), rejected=(1, "null")),
    ContractCase(Any, "Any", accepted=("a", 1, None, ["a"])),
)


class Untyped(TypedDict):
    """A TypedDict: a `type` that no `isinstance` check may be run against."""

    label: str


Unresolved = TypeVar("Unresolved")

# PS-20: the bound made visible. Each entry is an annotation outside the
# supported set, paired with the text the refusal must name it by -- because a
# refusal that does not say WHICH form it refused is the leaked internal
# message under a different name.
UNSUPPORTED_FORMS: tuple[tuple[Any, str], ...] = (
    (Callable[[int], str], "Callable"),
    (Mapping[str, int], "Mapping"),
    (Untyped, "Untyped"),
    (Annotated[int, "note"], "Annotated"),
    (Unresolved, "Unresolved"),
    (set[dict[str, int]], "set"),
    (tuple[()], "tuple"),
    (Path, "Path"),
    # A2: `Path`'s case wearing an `Enum`. Rendered by repr, satisfiable by no
    # payload -- so it is refused as an annotation, not as a model answer.
    (Compound, "Compound"),
    (set[Compound], "Compound"),
)


def stream(*events: dict) -> str:
    return "\n".join(json.dumps(e) for e in events) + "\n"


def assistant_event(text: str, stop_reason: str = "stop") -> dict:
    return {
        "type": "message_end",
        "message": {
            "role": "assistant",
            "content": [{"type": "text", "text": text}],
            "stopReason": stop_reason,
        },
    }


SUCCESS_STDOUT = stream(
    {"type": "session", "version": 3, "id": "abc"},
    {"type": "agent_start"},
    {"type": "message_end",
     "message": {"role": "user", "content": [{"type": "text", "text": "task"}]}},
    assistant_event("```json\n" + json.dumps(PLAN_JSON) + "\n```"),
)

# Captured verbatim (trimmed) from Pi 0.65.2: note the process exits 0.
ERROR_STDOUT = stream(
    {"type": "agent_start"},
    {
        "type": "message_end",
        "message": {
            "role": "assistant",
            "content": [],
            "stopReason": "error",
            "errorMessage": (
                '400 {"type":"error","error":'
                '{"message":"Your credit balance is too low"}}'
            ),
        },
    },
)


class FakeRunner:
    """Records the argv it was handed and replays a canned result (PS-10)."""

    def __init__(self, result: RunnerResult) -> None:
        self.result = result
        self.commands: list[list[str]] = []

    def __call__(self, command: Sequence[str]) -> RunnerResult:
        self.commands.append(list(command))
        return self.result


@pytest.fixture()
def call() -> GenerativeCall:
    return GenerativeCall(
        agent_name="TriageAgent",
        method_name="plan_task",
        system_prompt="You are the SeptaCore triage worker.",
        instruction="Produce a TaskPlan for the given bead.",
        arguments={"bead": {"id": "septa-9", "title": "a bead"}},
        state={"repo_root": Path("C:/repo"), "reviewed_bead_ids": []},
        return_type=TaskPlan,
        core_memory="## Core memory (MEMORY.md)\n\nIron Rail is law.",
    )


TEST_ENV = {"OPENCODE_API_KEY": "test-key"}


@pytest.fixture()
def strategy(tmp_path: Path) -> PiStrategy:
    (tmp_path / "history").mkdir()
    return PiStrategy(
        repo_root=tmp_path,
        env=TEST_ENV,
        runner=FakeRunner(RunnerResult(exit_code=0, stdout=SUCCESS_STDOUT)),
    )


class TestInvocationContract:
    def test_ps2_required_flags_are_always_present(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        command = strategy.build_command(
            call, tmp_path / "history" / "p.md", tmp_path / "history" / "s.md"
        )
        for flag in ("--print", "--mode", "json", "--no-tools", "--no-session", "--no-skills"):
            assert flag in command, f"{flag} is constitutionally required"

    def test_ps4_payload_travels_as_file_reference_never_inline(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        command = strategy.build_command(
            call, tmp_path / "history" / "p.md", tmp_path / "history" / "s.md"
        )
        assert any(arg.startswith("@") for arg in command), "payload must be an @file"
        # The instruction text itself must never appear in argv (shell corrupts it).
        assert not any(call.instruction in arg for arg in command)

    def test_ps13_repo_map_is_appended_to_the_system_prompt(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        mapped = replace(call, repo_map="## Modules\n- `strategies` - Pi adapter")
        rendered = strategy.render_system_prompt(mapped)
        assert "`strategies` - Pi adapter" in rendered
        assert rendered.startswith(call.system_prompt)

    def test_ps13_absent_repo_map_adds_nothing(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        assert "## Modules" not in strategy.render_system_prompt(call)

    def test_ps3_system_prompt_travels_as_a_file_path(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        system_path = tmp_path / "history" / "s.md"
        command = strategy.build_command(call, tmp_path / "history" / "p.md", system_path)
        value = command[command.index("--system-prompt") + 1]
        assert Path(value) == system_path.resolve()

    def test_ps12_no_argv_element_may_contain_a_newline(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        """Pi exits silently (150-byte stream, exit 0) on a newline in argv."""
        command = strategy.build_command(
            call, tmp_path / "history" / "p.md", tmp_path / "history" / "s.md"
        )
        offenders = [arg for arg in command if "\n" in arg]
        assert offenders == [], f"newline in argv kills pi: {offenders}"

    def test_ps3_system_prompt_file_written_under_history(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        path = strategy.write_system_prompt(call)
        assert path.parent == tmp_path / "history"
        body = path.read_text(encoding="utf-8")
        assert "You are the SeptaCore triage worker." in body
        assert "Iron Rail is law." in body

    def test_ps3_system_prompt_is_docstring_anchored_by_core_memory(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        rendered = strategy.render_system_prompt(call)
        assert "You are the SeptaCore triage worker." in rendered
        assert "Iron Rail is law." in rendered

    def test_ps3_core_memory_absent_leaves_bare_system_prompt(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        from dataclasses import replace

        rendered = strategy.render_system_prompt(replace(call, core_memory=""))
        assert rendered.strip() == "You are the SeptaCore triage worker."


class TestPayload:
    def test_ps4_payload_written_under_history_with_full_context(
        self, strategy: PiStrategy, call: GenerativeCall, tmp_path: Path
    ) -> None:
        path = strategy.write_payload(call)
        assert path.parent == tmp_path / "history", "artifacts belong in history/"
        assert path.is_file()
        body = path.read_text(encoding="utf-8")
        assert call.instruction in body
        assert "septa-9" in body, "arguments included"
        assert "reviewed_bead_ids" in body, "agent state included"
        assert "failing_test_path" in body, "output contract names the fields"
        assert "TaskPlan" in body

    def test_ps4_payload_serializes_non_json_state_without_crashing(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        body = strategy.render_payload(call)
        assert "C:/repo" in body or "C:\\\\repo" in body


class TestStreamParsing:
    def test_ps5_extracts_final_assistant_text(self) -> None:
        text = extract_assistant_text(SUCCESS_STDOUT)
        assert "septa-9" in text

    def test_ps6_reported_error_raises_despite_exit_zero(self) -> None:
        with pytest.raises(PiInvocationError, match="credit balance"):
            extract_assistant_text(ERROR_STDOUT)

    def test_ps5_no_assistant_message_raises(self) -> None:
        with pytest.raises(PiInvocationError):
            extract_assistant_text(stream({"type": "agent_start"}))


class TestDecoding:
    def test_ps8_decodes_fenced_json_into_declared_dataclass(self) -> None:
        plan = decode_payload("```json\n" + json.dumps(PLAN_JSON) + "\n```", TaskPlan)
        assert isinstance(plan, TaskPlan)
        assert plan.bead_id == "septa-9"
        assert plan.steps == tuple(PLAN_JSON["steps"]), "list coerced to declared tuple"

    def test_ps8_decodes_bare_json(self) -> None:
        assert decode_payload(json.dumps(PLAN_JSON), TaskPlan).rationale == "traces to SPEC-0003"

    def test_ps9_undecodable_payload_names_the_expected_type(self) -> None:
        with pytest.raises(PiDecodeError, match="TaskPlan"):
            decode_payload("I could not do that, sorry.", TaskPlan)

    def test_ps9_missing_required_field_rejected(self) -> None:
        with pytest.raises(PiDecodeError):
            decode_payload(json.dumps({"bead_id": "septa-9"}), TaskPlan)


class TestLeafTypeValidation:
    """PS-15/PS-16: the annotation binds at the leaves, not only at the shape.

    Every assertion here checks the *message*, not merely the exception type.
    Two of these inputs already raise against the unvalidated decoder for
    incidental reasons -- `'int' object is not iterable` leaking out of a
    `for` loop -- so a bare `pytest.raises(PiDecodeError)` would pass without
    the requirement being satisfied at all.
    """

    def test_ps15_wrong_scalar_type_is_rejected(self) -> None:
        with pytest.raises(PiDecodeError, match=r"bead_id: expected str, got int"):
            decode_payload(json.dumps(dict(PLAN_JSON, bead_id=42)), TaskPlan)

    def test_ps15_list_of_objects_against_a_tuple_of_str_is_rejected(self) -> None:
        """The measured live failure: 13 of 37 and 14 of 37 decoded plans.

        The decoder built a TaskPlan whose `steps` was a tuple of dicts and
        reported success, so `typed_ok=True` meant only that a TaskPlan had
        been constructed.
        """
        payload = json.dumps(dict(PLAN_JSON, steps=LIVE_MISTYPED_STEPS))
        with pytest.raises(PiDecodeError, match=r"steps\[0\]: expected str, got dict"):
            decode_payload(payload, TaskPlan)

    def test_ps15_null_for_a_non_optional_field_is_rejected(self) -> None:
        payload = json.dumps(dict(PLAN_JSON, rationale=None))
        with pytest.raises(PiDecodeError, match=r"rationale: expected str, got NoneType"):
            decode_payload(payload, TaskPlan)

    def test_ps15_a_json_boolean_is_not_an_integer(self) -> None:
        """`isinstance(True, int)` is True, so bool needs an explicit carve-out.

        Without one, a decoder written as a plain isinstance check accepts
        `true` for an integer field and reports it as validated.
        """
        with pytest.raises(PiDecodeError, match=r"count: expected int, got bool"):
            decode_payload(json.dumps({"count": True, "ratio": 1.5}), Numbers)

    def test_ps15_an_integer_satisfies_a_float_annotation(self) -> None:
        """The trap runs the other way too: `isinstance(1, float)` is False.

        JSON has a single numeric type, so rejecting this would fail the
        literal `2` against a float field.
        """
        numbers = decode_payload(json.dumps({"count": 3, "ratio": 2}), Numbers)
        assert numbers.ratio == 2
        assert isinstance(numbers.ratio, float), "converted, not merely accepted"

    def test_ps15_an_integral_json_number_satisfies_an_int_annotation(self) -> None:
        """The float carve-out's reasoning, applied in the other direction too.

        JSON has one numeric type, so `3.0` and `3` are the same number
        written twice. The first implementation accepted an int for a float
        field and rejected `3.0` for an int field, which is the same argument
        used once.
        """
        numbers = decode_payload('{"count": 3.0, "ratio": 1.5}', Numbers)
        assert numbers.count == 3
        assert isinstance(numbers.count, int), "converted, not merely accepted"
        with pytest.raises(PiDecodeError, match=r"count: expected int, got float"):
            decode_payload('{"count": 3.5, "ratio": 1.5}', Numbers)

    def test_ps15_a_nested_dataclass_rejection_names_the_path_and_the_type(self) -> None:
        """The one rejection site that named none of the three.

        Two different failures produced byte-identical messages, and the
        branch had no test at all.
        """
        with pytest.raises(
            PiDecodeError, match=r"\$\.inner: expected an object of type Inner, got str"
        ):
            decode_payload('{"inner": "x"}', Outer)
        with pytest.raises(PiDecodeError) as from_number:
            decode_payload('{"inner": 5}', Outer)
        with pytest.raises(PiDecodeError) as from_text:
            decode_payload('{"inner": "x"}', Outer)
        assert str(from_number.value) != str(from_text.value), (
            "two different failures owe two different diagnostics"
        )

    def test_ps15_a_union_with_one_structured_arm_keeps_the_leaf_cause(self) -> None:
        """PS-15's own headline complaint, reintroduced one level up.

        `Optional[Inner]` given `{"label": 5}` raised `$: expected Inner |
        null, got dict`, which says only that a dict is not the union -- the
        nested rejection that actually happened was discarded by the `except`
        that tries the next arm. PS-15 exists because two different failures
        produced byte-identical diagnostics; this produced exactly that again.
        """
        with pytest.raises(PiDecodeError, match=r"\$\.label: expected str, got int"):
            decode_payload('{"label": 5}', Optional[Inner])  # noqa: UP045
        with pytest.raises(PiDecodeError) as from_number:
            decode_payload('{"label": 5}', Optional[Inner])  # noqa: UP045
        with pytest.raises(PiDecodeError) as from_array:
            decode_payload('{"label": []}', Optional[Inner])  # noqa: UP045
        assert str(from_number.value) != str(from_array.value), (
            "two different failures owe two different diagnostics"
        )

    def test_ps15_a_union_prefers_the_arm_the_payload_already_satisfies(self) -> None:
        """`float | int` given `2` returned `2.0`.

        The first arm won and PS-15's float carve-out then rewrote a value that
        an arm of the same union matched exactly. A carve-out exists because
        JSON has one numeric type; it is not a licence to convert a payload
        away from the arm it already is.
        """
        value = decode_payload("2", Union[float, int])  # noqa: UP007
        assert type(value) is int, "the int arm matched exactly; nothing to convert"
        assert type(decode_payload("2.0", Union[float, int])) is float  # noqa: UP007

    def test_ps16_a_bare_string_is_not_a_sequence_of_strings(self) -> None:
        """A str against `tuple[str, ...]` is iterated one character at a time.

        The result passes every structural check downstream: it is a tuple,
        of strings, of length nineteen.
        """
        payload = json.dumps(dict(PLAN_JSON, steps="author failing test"))
        with pytest.raises(PiDecodeError, match=r"steps: expected an array of str, got str"):
            decode_payload(payload, TaskPlan)

    def test_ps16_an_object_is_not_a_sequence_of_strings(self) -> None:
        """Iterating a dict harvests its keys and discards every value."""
        payload = json.dumps(dict(PLAN_JSON, steps={"first": "x", "second": "y"}))
        with pytest.raises(PiDecodeError, match=r"steps: expected an array of str, got dict"):
            decode_payload(payload, TaskPlan)

    def test_ps16_a_number_where_a_sequence_is_declared_names_the_contract(self) -> None:
        """This already raises, but with `'int' object is not iterable`.

        A leaked TypeError from a `for` loop is an implementation detail, not
        a diagnostic naming the declared contract.
        """
        payload = json.dumps(dict(PLAN_JSON, steps=5))
        with pytest.raises(PiDecodeError, match=r"steps: expected an array of str, got int"):
            decode_payload(payload, TaskPlan)


class TestRenderedContract:
    """PS-19/PS-21: the rendered contract is the model's only channel.

    Pi runs under `--no-tools` (PS-2), so the agent cannot open the module and
    read the annotation. Whatever the renderer drops, the model never sees --
    and the decoder enforces it regardless.
    """

    def test_ps19_the_production_contract_states_the_element_type(self) -> None:
        """The measured defect: 28 of 28 violating runs violated this clause.

        Every preserved plan emitted `steps` as a JSON array, which is all the
        prompt asked for. Zero violated a constraint the prompt did state.
        """
        rendered = describe_type(TaskPlan)
        assert "- `steps`: tuple[str, ...]" in rendered
        assert "- `open_questions`: tuple[str, ...]" in rendered
        assert "- `steps`: tuple\n" not in rendered, "bare origin, element type dropped"

    def test_ps19_every_type_parameter_reaches_the_model(self) -> None:
        for case in CONTRACT_CORPUS:
            assert describe_type(case.annotation) == (
                f"Return a JSON value of type `{case.rendered}`."
            ), f"{case.annotation!r} is rendered without its parameters"

    def test_ps19_optional_and_pep604_are_one_type_and_render_alike(self) -> None:
        """`Optional[X]` and `X | None` differ only in spelling.

        They rendered differently -- `Optional` survived only as a bare word
        while the PEP 604 form rendered correctly by accident, because
        `types.UnionType` has no `__name__` -- so the contract depended on
        which spelling the annotation's author happened to choose.
        """
        legacy, modern = Optional[Inner], Inner | None  # noqa: UP045
        assert describe_type(legacy) == describe_type(modern)
        optional_str = Optional[str]  # noqa: UP045
        assert "null" in describe_type(optional_str), "JSON's word, not Python's"
        assert "NoneType" not in describe_type(optional_str)

    def test_ps21_a_self_referential_contract_terminates(self) -> None:
        """A recursive expansion would not return at all; this bounds it."""
        rendered = describe_type(Node)
        assert "- `child`: Node | null" in rendered, "rendered by name"
        assert rendered.count("with fields:") == 1, "expanded at most once"


@dataclass(frozen=True)
class Purposed:
    """PS-24: one field declaring a purpose, one declaring none.

    Both are needed in one fixture. The purposed field proves the sentence
    reaches the contract; the plain field proves the clause is additive, which
    is the property that keeps every existing rendered contract unchanged.
    """

    described: str = field(
        default="",
        metadata={"purpose": "What this field is for, stated at the contract."},
    )
    plain: str = ""


class TestFieldPurpose:
    """PS-24: a field's declared purpose reaches the model at the contract.

    Measured, not supposed. An external benchmark scored 0.10 against a raw-Pi
    control's 0.90 over 8 discordant pairs (p = 0.0078) on a fixture whose
    correct answer is to record an unverifiable assumption in `open_questions`;
    nine of the ten failures were that omission. `plan_task`'s docstring already
    carried a 534-character paragraph demanding exactly that, and it reaches the
    payload intact. The control's whole advantage was one sentence beside the
    field in its output contract. Placement, not volume.
    """

    def test_ps24_a_declared_purpose_reaches_the_rendered_contract(self) -> None:
        rendered = describe_type(Purposed)
        assert (
            "- `described`: str — What this field is for, stated at the contract."
            in rendered
        ), "the purpose is not stated at the point of the output contract"

    def test_ps24_a_field_without_a_purpose_renders_exactly_as_before(self) -> None:
        """Additive: no existing contract may change meaning under PS-24."""
        rendered = describe_type(Purposed)
        assert "- `plain`: str\n" in rendered or rendered.endswith("- `plain`: str")
        assert "- `plain`: str —" not in rendered, "an em dash with nothing after it"

    def test_ps24_every_taskplan_field_declares_a_purpose(self) -> None:
        """D4: a mechanism exercised on one field is a mechanism with one test."""
        missing = [
            f.name for f in dataclasses_fields(TaskPlan) if not f.metadata.get("purpose")
        ]
        assert missing == [], f"TaskPlan fields with no declared purpose: {missing}"

    def test_ps24_the_open_questions_purpose_is_the_benchmarked_sentence(self) -> None:
        """The one field the measurement is actually about."""
        rendered = describe_type(TaskPlan)
        line = next(
            line for line in rendered.splitlines() if line.startswith("- `open_questions`")
        )
        assert line.startswith("- `open_questions`: tuple[str, ...] — "), line
        assert len(line) > len("- `open_questions`: tuple[str, ...] — "), (
            "open_questions reaches the contract with a type and no purpose, which "
            "is the measured 0.10-against-0.90 configuration"
        )

    def test_ps24_a_purpose_is_documentation_and_never_a_constraint(self) -> None:
        """PS-24's scope statement, executable.

        PS-20 binds renderer and decoder over TYPES. A purpose is enforced by
        nothing, so a payload that flatly contradicts one is still valid — and
        PS-20's corpus guard is not expected to cover purpose strings. Reading a
        purpose as a constraint would make PS-20 false in its own direction.
        """
        decoded = decode_payload(
            json.dumps({"described": "nothing to do with the stated purpose",
                        "plain": "x"}),
            Purposed,
        )
        assert decoded == Purposed(
            described="nothing to do with the stated purpose", plain="x"
        )


class TestPromptDecoderAgreement:
    """PS-20: the renderer and the decoder are two walks over one tree.

    They diverged in both directions at once. The prompt asked for `tuple`
    while the decoder demanded `tuple[str, ...]`; and the decoder waved
    unions through entirely while nothing in the gate could observe either.
    One corpus feeds both walks so they cannot drift apart again silently.
    """

    def test_ps20_every_payload_the_annotation_admits_is_decoded(self) -> None:
        """The direction a naive tightening breaks: valid input rejected."""
        for case in CONTRACT_CORPUS:
            for payload in case.accepted:
                decode_payload(json.dumps(payload), case.annotation)

    def test_ps20_every_payload_the_annotation_forbids_is_rejected(self) -> None:
        """The direction PS-15 claimed and did not deliver."""
        for case in CONTRACT_CORPUS:
            for payload in case.rejected:
                with pytest.raises(PiDecodeError):
                    decode_payload(json.dumps(payload), case.annotation)

    def test_ps20_a_heterogeneous_tuple_accepts_its_own_payload(self) -> None:
        """Regression: `args[0]` was applied to every element.

        `tuple[str, int]` given `["a", 1]` raised `expected str, got int` --
        a valid payload refused by the decoder that renders it.
        """
        assert decode_payload('["a", 1]', tuple[str, int]) == ("a", 1)

    def test_ps20_a_fixed_length_tuple_rejects_the_wrong_arity(self) -> None:
        """`tuple[str, int]` declares two elements, so three is not a match."""
        with pytest.raises(PiDecodeError, match=r"expected 2 elements"):
            decode_payload('["a", 1, "extra"]', tuple[str, int])

    def test_ps20_a_union_arm_is_validated_rather_than_waved_through(self) -> None:
        """`str | None` given `12345` returned `12345` -- the exact
        permissiveness class PS-15 exists to close, inside PS-15's own fix."""
        with pytest.raises(PiDecodeError, match=r"\$: expected str \| null, got int"):
            decode_payload("12345", Optional[str])  # noqa: UP045

    def test_ps20_an_annotation_outside_the_supported_set_raises_in_both_walks(
        self,
    ) -> None:
        """The bound. As an unbounded absolute the requirement was false.

        `Callable`, `Mapping`, `TypedDict`, `Annotated` and unresolved type
        variables fell through the decoder to `return value` while the renderer
        rendered them by `repr` -- so this requirement's own guard test
        certified the divergence it forbids. Weakening it into vagueness would
        make it true and useless; bounding it keeps it exact and turns the hole
        into a refusal that names the form it refused.
        """
        for annotation, named in UNSUPPORTED_FORMS:
            with pytest.raises(UnsupportedAnnotationError) as rendered:
                describe_type(annotation)
            assert named in str(rendered.value), "a refusal must name the form"
            with pytest.raises(UnsupportedAnnotationError) as decoded:
                decode_payload("null", annotation)
            assert named in str(decoded.value)

    def test_ps20_every_supported_form_survives_both_walks(self) -> None:
        """The other half of a bound: inside the set, nothing raises.

        A bound that refuses too much is the same defect as one that refuses
        too little, so the corpus is walked through the refusal check too.
        """
        for case in CONTRACT_CORPUS:
            assert describe_type(case.annotation).startswith("Return a JSON")

    def test_ps20_an_unsupported_annotation_is_not_a_model_failure(self) -> None:
        """It is our defect, so it may not arrive wearing the model's type.

        A `PiDecodeError` says the model answered badly. An annotation the
        harness cannot both render and enforce says nothing about the model at
        all, and it is raised by the renderer as well, before a token is spent.
        """
        with pytest.raises(UnsupportedAnnotationError) as caught:
            decode_payload("null", Callable[[int], str])
        assert not isinstance(caught.value, PiDecodeError)

    def test_ps20_a_typeddict_is_refused_rather_than_leaking_isinstance(self) -> None:
        """`isinstance(SomeTypedDict, type)` is True, so it routed to the
        dataclass branch and rejected every payload -- valid ones included --
        with `TypedDict does not support instance and class checks`, an
        internal message reported as if the model had produced bad output."""
        with pytest.raises(UnsupportedAnnotationError) as caught:
            decode_payload('{"label": "x"}', Untyped)
        assert "instance and class checks" not in str(caught.value)

    def test_ps20_a_callable_never_reaches_the_rendered_contract(self) -> None:
        """It rendered as `Callable[[<class 'int'>], str]` -- a Python repr
        shown to a model as a JSON contract -- and enforced nothing at all."""
        with pytest.raises(UnsupportedAnnotationError):
            describe_type(Callable[[int], str])

    def test_ps20_a_set_of_objects_is_refused_before_unhashable_leaks(self) -> None:
        """`set[dict]` leaked `unhashable type: 'dict'` from the constructor.

        No JSON payload can satisfy it, so it is refused as an annotation
        rather than as a model answer.
        """
        with pytest.raises(UnsupportedAnnotationError):
            decode_payload('[{"a": 1}]', set[dict[str, int]])

    def test_ps20_an_unconstrained_set_diagnoses_an_unhashable_element(self) -> None:
        """Bare `set` states no element contract, so the payload decides.

        The annotation is supported and the payload is not, which is a model
        failure -- but the diagnostic owes the path and the contract, not
        `unhashable type: 'dict'` leaked out of a constructor.
        """
        with pytest.raises(PiDecodeError, match=r"\$: expected a set of hashable"):
            decode_payload('[{"a": 1}]', set)

    def test_ps20_a_json_boolean_does_not_satisfy_an_integer_enum(self) -> None:
        """A1. The contract rendered `0 | 1 | 2` and the decoder returned
        `Level.LOW` for `true`, because `Enum.__call__` looks its argument up
        in a dict keyed by member value and `hash(True) == hash(1)`. That is
        PS-15's boolean carve-out contradicted at the one scalar-admitting
        branch that never applied it, and PS-20's divergence in the direction
        that enforces less than it renders."""
        assert describe_type(Level) == "Return a JSON value of type `0 | 1 | 2`."
        for payload in ("true", "false"):
            with pytest.raises(PiDecodeError, match=r"\$: expected 0 \| 1 \| 2"):
                decode_payload(payload, Level)

    def test_ps20_an_enum_decodes_to_the_member_not_the_raw_value(self) -> None:
        """The annotation says the field holds a `Level`, and every caller
        downstream is entitled by that annotation to assume so."""
        assert decode_payload("1", Level) is Level.LOW
        assert decode_payload('"red"', Color) is Color.RED

    def test_ps20_an_enum_of_non_scalar_members_is_refused_by_both_walks(self) -> None:
        """A2. `_ensure_supported` admitted any `Enum` subclass without asking
        what its members hold, so an annotation whose contract no payload can
        satisfy was rendered as a Python repr and enforced against nothing --
        exactly the `Path`/`datetime` case, one class hierarchy over."""
        with pytest.raises(UnsupportedAnnotationError) as rendered:
            describe_type(Compound)
        assert "(1, 2)" not in str(rendered.value), "the repr must not be the contract"
        with pytest.raises(UnsupportedAnnotationError):
            decode_payload("[1, 2]", Compound)

    def test_ps20_a_set_annotation_is_satisfiable_from_json(self) -> None:
        """JSON has no set literal, so an array is the only payload possible.

        A bare `set` annotation rejected every payload that exists, and its
        parameterised form returned a `list` labelled as a `set`.
        """
        assert decode_payload('["a", "a", "b"]', set[str]) == {"a", "b"}
        assert isinstance(decode_payload('["a"]', frozenset[str]), frozenset)


class TestUndecodableEvidence:
    """PS-17/PS-18/PS-22/PS-23: a refusal stays undecodable, but stops being
    invisible, and it is told from an answer by counting rather than reading.

    The live case (septa-69): the model answered `I need to understand the
    current implementation before I can...`, which terminates normally with
    `stopReason` of `stop`, and the harness reported it identically to broken
    JSON while discarding the text that showed the difference.
    """

    REFUSAL = (
        "I need to understand the current implementation before I can produce a "
        "plan. The bead references a decoder I cannot inspect, and the context "
        "provided does not include its behaviour on malformed input. Let me read "
        "the relevant files first, or provide the decoder's contract and I will "
        "plan against it directly."
    )

    def test_ps17_decode_error_preserves_the_complete_assistant_text(self) -> None:
        """The message truncates at 200 characters; the exception must not."""
        assert len(self.REFUSAL) > 200, "fixture must exceed the truncation point"
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(self.REFUSAL, TaskPlan)
        assert caught.value.assistant_text == self.REFUSAL, "full text, not a prefix"

    def test_ps17_decode_error_carries_the_declared_return_type(self) -> None:
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(self.REFUSAL, TaskPlan)
        assert caught.value.return_type is TaskPlan

    def test_ps17_a_payload_that_parses_but_fails_the_contract_keeps_its_text(
        self,
    ) -> None:
        """A rejection at construction travels the same path as a reply that
        never parsed, and owes the same evidence.

        The fixture is the live shape from septa-34: a model returned `steps`
        as a list of objects. Nothing rejects that yet - the decoder validates
        shape and not the annotation - so the rejection here is the missing
        required field, and the evidence contract is what is under test.
        """
        payload = json.dumps(
            {k: v for k, v in dict(PLAN_JSON, steps=LIVE_MISTYPED_STEPS).items()
             if k != "rationale"}
        )
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(payload, TaskPlan)
        assert caught.value.assistant_text == payload

    def test_ps17_complete_binds_the_terminating_stop_reason(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        """A truncated response and a refusal are different events.

        `stopReason` of `length` means the provider cut the response off
        mid-object; the model did not author a malformed answer. Both raise
        PiDecodeError today with nothing to tell them apart.
        """
        (tmp_path / "history").mkdir()
        truncated = stream(assistant_event('{"bead_id": "septa-69", "steps": [', "length"))
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            runner=FakeRunner(RunnerResult(exit_code=0, stdout=truncated)),
        )
        with pytest.raises(PiDecodeError) as caught:
            strategy.complete(call)
        assert caught.value.stop_reason == "length"

    def test_ps17_a_refusal_reports_the_stop_reason_that_ended_it(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        (tmp_path / "history").mkdir()
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            runner=FakeRunner(
                RunnerResult(exit_code=0, stdout=stream(assistant_event(self.REFUSAL)))
            ),
        )
        with pytest.raises(PiDecodeError) as caught:
            strategy.complete(call)
        assert caught.value.stop_reason == "stop", "the model chose to say this"
        assert caught.value.assistant_text == self.REFUSAL

    def test_ps18_a_refusal_is_not_classified_by_its_wording(self) -> None:
        """The prohibition, pinned negatively.

        No refusal signal exists in the transport, so any classifier here
        would be reading prose with no ground truth to be measured against.
        A refusal and a truncated object must therefore raise the same type,
        and neither may be converted into a value of the return type.

        Article I: an earlier form of this test ended in `assert not
        isinstance(caught.value, TaskPlan)` against a `PiDecodeError`, which no
        mutation of the strategy could ever falsify. What the requirement
        actually forbids is an outcome that *differs* by wording, so that is
        what is compared.
        """
        outcomes = []
        for text in (self.REFUSAL, '{"bead_id": "septa-69", "steps": ['):
            with pytest.raises(PiDecodeError) as caught:
                decode_payload(text, TaskPlan)
            assert type(caught.value) is PiDecodeError, "no refusal-specific subclass"
            assert caught.value.assistant_text == text, "evidence kept, not judged"
            assert caught.value.return_type is TaskPlan
            outcomes.append(
                (type(caught.value), caught.value.return_type, caught.value.classification)
            )
        assert len(set(outcomes)) == 1, (
            "prose and a truncated object must reach the caller identically"
        )

    def test_ps22_one_block_after_courtesy_prose_is_the_answer(self) -> None:
        """Branch 1. The over-rejection that made this rule a live-run hazard.

        `Sure! Here you go:` in front of one compliant block is the commonest
        shape a model emits. Refusing it depresses live runs for a reason
        unrelated to correctness, and depresses them invisibly: every such
        rejection is indistinguishable downstream from a model that failed.
        There is one block, so there is nothing to choose between and nothing
        being mined.
        """
        text = "Sure! Here you go:\n\n```json\n" + json.dumps(PLAN_JSON) + "\n```\n"
        assert isinstance(decode_payload(text, TaskPlan), TaskPlan)

    def test_ps22_a_valid_illustration_inside_a_decline_is_the_named_residue(
        self,
    ) -> None:
        """Branch 1's cost, pinned so it cannot be misread as an oversight.

        This is the septa-69 case: a decline that illustrates its point with a
        block that happens to satisfy the contract is decoded again. It is
        narrowed rather than closed -- branch 4 catches the commoner shape,
        where the illustration is a sketch and fails -- and closing it entirely
        needs the typed decline PS-17 declined to add, for reasons that hold.
        """
        text = (
            self.REFUSAL
            + "\n\nIf it helps, the shape I would be filling in is:\n\n```json\n"
            + json.dumps(PLAN_JSON)
            + "\n```\n"
        )
        assert isinstance(decode_payload(text, TaskPlan), TaskPlan)

    def test_ps22_no_block_and_no_json_is_classified_a_refusal(self) -> None:
        """Branch 3: the septa-69 reply, reported as what it structurally is.

        Nothing here reads the prose -- the classification is `no fenced
        delimiter, and the whole reply does not parse`, which a truncated
        object satisfies exactly as a decline does (PS-18).
        """
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(self.REFUSAL, TaskPlan)
        assert caught.value.classification == "refusal"
        assert caught.value.assistant_text == self.REFUSAL
        assert "TaskPlan" in str(caught.value)

    def test_ps22_refusal_is_a_structural_name_and_not_a_claim_of_intent(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        """A provider truncation lands on branch 3 exactly as a decline does.

        That is required, not tolerated: PS-18 forecloses knowing intent, so
        the classification may only say the reply carried no usable payload.
        `stop_reason` of `length` stays the one signal separating the two, and
        the classification must not be read as replacing it.
        """
        (tmp_path / "history").mkdir()
        truncated = stream(assistant_event('{"bead_id": "septa-69", "steps": [', "length"))
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            runner=FakeRunner(RunnerResult(exit_code=0, stdout=truncated)),
        )
        with pytest.raises(PiDecodeError) as caught:
            strategy.complete(call)
        assert caught.value.classification == "refusal", "structural, not intent"
        assert caught.value.stop_reason == "length", "the signal that does separate"

    def test_ps22_a_hedged_block_that_fails_the_contract_is_a_refusal(self) -> None:
        """Branch 4: the model hedged and illustrated, and the sketch fails.

        Both pieces of evidence survive -- the whole reply, and the validation
        cause that says which clause the sketch missed.
        """
        text = (
            self.REFUSAL
            + "\n\nRoughly:\n\n```json\n"
            + json.dumps({k: v for k, v in PLAN_JSON.items() if k != "rationale"})
            + "\n```\n"
        )
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(text, TaskPlan)
        assert caught.value.classification == "refusal"
        assert caught.value.assistant_text == text
        assert "rationale" in str(caught.value), "the cause names the missing clause"

    def test_ps22_a_lone_failing_block_is_a_decode_error(self) -> None:
        """Branch 5: no prose, so the model answered and the answer is wrong."""
        text = (
            "```json\n"
            + json.dumps({k: v for k, v in PLAN_JSON.items() if k != "rationale"})
            + "\n```\n"
        )
        with pytest.raises(PiDecodeError) as caught:
            decode_payload(text, TaskPlan)
        assert caught.value.classification == "decode"

    def test_ps22_a_fence_inside_a_json_string_is_not_a_delimiter(self) -> None:
        """The scan was lexical over the whole reply, string contents included.

        A compliant payload whose `rationale` quotes a code fence was counted
        as carrying a fenced block and refused. Fences are markdown, so they
        are detected the way markdown defines them -- a delimiter opens a line
        -- and JSON forbids a raw newline inside a string, so no line of a
        payload can begin with one.
        """
        payload = dict(PLAN_JSON, rationale="fence it: ```json ... ``` like so")
        plan = decode_payload(json.dumps(payload), TaskPlan)
        assert plan.rationale == payload["rationale"]

    def test_ps22_more_than_one_fenced_block_is_ambiguous(self) -> None:
        """Two blocks and no structural way to know which is the answer."""
        text = (
            "```json\n{}\n```\n\nand the corrected version:\n\n```json\n"
            + json.dumps(PLAN_JSON)
            + "\n```"
        )
        with pytest.raises(PiDecodeError, match=r"2 fenced blocks"):
            decode_payload(text, TaskPlan)

    def test_ps22_a_fenced_object_alone_still_decodes(self) -> None:
        """The cost of the rule, pinned so it cannot grow.

        Surrounding whitespace is not prose, and a compliant reply must keep
        decoding -- rejecting it would be the same class of defect one step
        further on.
        """
        text = "\n```json\n" + json.dumps(PLAN_JSON) + "\n```\n"
        assert isinstance(decode_payload(text, TaskPlan), TaskPlan)

    def test_ps23_the_stop_reason_is_the_terminating_messages(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        """Read off the last TEXT-BEARING message, a truncated turn said `stop`.

        A provider that cuts the turn off after the last content block emits a
        terminating message carrying `length` and no text. PS-18 names that as
        the one real structural signal at this seam, and it was being
        overwritten by the deliberate stop of an earlier message.
        """
        (tmp_path / "history").mkdir()
        stdout = stream(
            assistant_event('{"bead_id": "septa-69", "steps": [', "stop"),
            {"type": "message_end",
             "message": {"role": "assistant", "content": [], "stopReason": "length"}},
        )
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            runner=FakeRunner(RunnerResult(exit_code=0, stdout=stdout)),
        )
        with pytest.raises(PiDecodeError) as caught:
            strategy.complete(call)
        assert caught.value.stop_reason == "length", "the turn was truncated"
        assert caught.value.assistant_text == '{"bead_id": "septa-69", "steps": ['

    def test_ps18_extract_assistant_text_still_returns_the_bare_string(self) -> None:
        """The refusal must not be intercepted during extraction.

        PS-6's guard fires on transport failure only. A refusal terminates
        normally, and the extracted text is what an external consumer records
        as the model's actual output.
        """
        text = extract_assistant_text(stream(assistant_event(self.REFUSAL)))
        assert text == self.REFUSAL
        assert isinstance(text, str)


class TestEndToEnd:
    def test_ps1_ps10_complete_returns_typed_value_without_network(
        self, strategy: PiStrategy, call: GenerativeCall
    ) -> None:
        result = strategy.complete(call)
        assert isinstance(result, TaskPlan)
        assert result.bead_id == "septa-9"
        runner = strategy.runner
        assert isinstance(runner, FakeRunner)
        assert len(runner.commands) == 1, "exactly one Pi invocation per call"

    def test_ps11_unresolvable_executable_raises_invocation_error(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        """Regression: bare `pi` is pi.cmd on Windows and cannot be launched
        by name, which surfaced as a raw FileNotFoundError."""
        (tmp_path / "history").mkdir()
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            executable="septacore-nonexistent-binary",
        )
        with pytest.raises(PiInvocationError, match="septacore-nonexistent-binary"):
            strategy.complete(call)

    def test_ps11_resolves_executable_through_path(self, tmp_path: Path) -> None:
        resolved = resolve_executable(sys.executable)
        assert Path(resolved).is_file(), "an absolute path passes through"
        with pytest.raises(PiInvocationError, match="not-on-path-anywhere"):
            resolve_executable("not-on-path-anywhere")

    def test_ps14_runner_detaches_child_stdin(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Pi blocks forever on an open stdin.

        Measured: the live default-provider call was killed after nine
        minutes with zero bytes on stdout and stderr, while the identical
        invocation with stdin closed finished in sixty-two seconds. Only the
        real runner is affected -- the injected fake has no stdin at all,
        which is why the whole suite stayed green over a hang.
        """
        captured: dict[str, object] = {}

        def fake_run(argv: Sequence[str], **kwargs: object) -> object:
            captured.update(kwargs)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        monkeypatch.setattr(strategies.subprocess, "run", fake_run)
        monkeypatch.setattr(strategies, "resolve_executable", lambda name: name)

        strategies.subprocess_runner(["pi", "--print"])

        assert captured["stdin"] is subprocess.DEVNULL

    # An end-to-end variant of PS-14 -- launching a child that reads stdin
    # through the real runner -- was written and then deleted. Under pytest,
    # stdin is already at EOF, so the child reads nothing whether or not
    # DEVNULL is passed: the test passed with the fix removed and could not
    # fail. Article I calls that coverage theater. The pin is the assertion
    # above, on the invocation contract; the behaviour itself was verified by
    # running the harness for real (SPEC-0003, PS-14 provenance).

    def test_ps7_nonzero_exit_raises_with_stderr(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        (tmp_path / "history").mkdir()
        strategy = PiStrategy(
            repo_root=tmp_path,
            env=TEST_ENV,
            runner=FakeRunner(RunnerResult(exit_code=127, stdout="", stderr="pi: not found")),
        )
        with pytest.raises(PiInvocationError, match="not found"):
            strategy.complete(call)

    def test_mc4_missing_credential_fails_before_any_subprocess(
        self, tmp_path: Path, call: GenerativeCall
    ) -> None:
        (tmp_path / "history").mkdir()
        runner = FakeRunner(RunnerResult(exit_code=0, stdout=SUCCESS_STDOUT))
        strategy = PiStrategy(repo_root=tmp_path, env={}, runner=runner)
        with pytest.raises(MissingCredentialError, match="OPENCODE_API_KEY"):
            strategy.complete(call)
        assert runner.commands == [], "must fail before launching anything"

    def test_mc1_mc6_strategy_uses_resolved_defaults(self, tmp_path: Path) -> None:
        (tmp_path / "history").mkdir()
        strategy = PiStrategy(repo_root=tmp_path, env=TEST_ENV)
        assert strategy.config.provider == "opencode-go"
        assert strategy.config.model == "deepseek-v4-pro"

    def test_mc2_strategy_honours_environment_override(self, tmp_path: Path) -> None:
        (tmp_path / "history").mkdir()
        strategy = PiStrategy(
            repo_root=tmp_path,
            env={"SEPTACORE_PROVIDER": "openrouter", "SEPTACORE_MODEL": "a/b",
                 "OPENROUTER_API_KEY": "k"},
        )
        assert strategy.config.provider == "openrouter"
        assert strategy.config.model == "a/b"
