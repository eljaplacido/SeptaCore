"""NOOA-style agent kernel: typed state, deterministic tools, generative loops.

This is the minimal Level 0/1 runtime for the pattern mandated by AGENTS.md
Article II. It is deliberately dependency-free. The kernel provides three
things:

1. ``SeptaAgent`` — a dataclass base binding all agent state to typed
   instance fields, with a compiled, auditable system prompt derived from
   the class docstring.
2. ``@generative`` — the marker for LLM-delegated methods. The decorated
   method's body is ``...``; at call time the kernel compiles the method
   docstring, bound arguments, and return annotation into a
   ``GenerativeCall`` and hands it to the agent's ``LLMStrategy``.
3. ``LLMStrategy`` — the single seam between deterministic code and
   inference. Tests inject a stub strategy; production binds a real
   provider adapter here. No other code path may invoke a model.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from typing import Any, Protocol, TypeVar, get_type_hints

from septacore.memory import CoreMemory
from septacore.repomap import RepoMap

_GENERATIVE_ATTR = "__septacore_generative__"

# Runtime wiring fields: injected collaborators, not operational state.
# Excluded from state snapshots (AGENTS.md, Article II rule 1).
_WIRING_FIELDS = frozenset({"strategy", "core_memory", "repo_map"})

F = TypeVar("F", bound=Callable[..., Any])


class MissingStrategyError(RuntimeError):
    """Raised when a generative method is invoked with no LLM strategy bound."""


@dataclass(frozen=True)
class GenerativeCall:
    """The fully compiled, auditable payload for one generative invocation.

    The prompt is *derived*, never hand-written: ``system_prompt`` comes from
    the agent class docstring, ``instruction`` from the method docstring, and
    ``return_type`` from the method's return annotation. Changing the code
    changes the prompt — there is no second source of truth.
    """

    agent_name: str
    method_name: str
    system_prompt: str
    instruction: str
    arguments: dict[str, Any]
    state: dict[str, Any]
    return_type: Any
    # CM-6: rendered bounded core memory block; empty when none is bound.
    core_memory: str = ""
    # RM-8: rendered repository map, so the agent plans against real paths.
    repo_map: str = ""


class LLMStrategy(Protocol):
    """The inference seam. Implementations must return an instance of
    ``call.return_type`` (structured output matching the annotation)."""

    def complete(self, call: GenerativeCall) -> Any: ...


def generative(method: F) -> F:
    """Mark an ellipsis-bodied method as an LLM-delegated generative loop.

    Usage::

        @generative
        def plan_task(self, goal: str) -> TaskPlan:
            \"\"\"Produce a step-by-step plan for the goal.\"\"\"
            ...

    The body MUST be ``...`` — any logic placed there is dead code and is
    never executed. The kernel intercepts the call, compiles the prompt from
    the docstring and signature, and delegates to the agent's strategy.
    """
    if not (method.__doc__ and method.__doc__.strip()):
        raise TypeError(
            f"@generative method {method.__qualname__!r} needs a docstring: "
            "the docstring IS the task prompt (AGENTS.md, Article II)."
        )

    signature = inspect.signature(method)

    @functools.wraps(method)
    def wrapper(self: SeptaAgent, *args: Any, **kwargs: Any) -> Any:
        # KN-6: the strategy check precedes compilation. Compiling first lets
        # CoreMemory.render() raise an overflow that masks the real fault, so
        # the diagnostic names the wrong problem -- and it does prompt-building
        # work for a call that cannot proceed. KN-7: the test is identity, not
        # truthiness, so a bound-but-falsy strategy is still used.
        if self.strategy is None:
            raise MissingStrategyError(
                f"{type(self).__name__}.{method.__name__} is generative but "
                "no LLMStrategy is bound. Pass strategy=... when constructing "
                "the agent."
            )
        bound = signature.bind(self, *args, **kwargs)
        bound.apply_defaults()
        arguments = {k: v for k, v in bound.arguments.items() if k != "self"}
        return self.strategy.complete(self._compile_call(method, arguments))

    setattr(wrapper, _GENERATIVE_ATTR, True)
    return wrapper  # type: ignore[return-value]


def is_generative(method: Any) -> bool:
    """True if *method* was marked with ``@generative``."""
    return getattr(method, _GENERATIVE_ATTR, False)


@dataclass
class SeptaAgent:
    """Base class for all SeptaCore agents.

    Subclasses declare their entire operational state as typed dataclass
    fields — no globals, no hidden dictionaries (AGENTS.md, Article II).
    The subclass docstring is compiled verbatim into the system prompt of
    every generative call the agent makes.
    """

    strategy: LLMStrategy | None = field(default=None, repr=False)
    core_memory: CoreMemory | None = field(default=None, repr=False)
    repo_map: RepoMap | None = field(default=None, repr=False)

    def snapshot_state(self) -> dict[str, Any]:
        """Deterministic tool: serializable snapshot of all typed state
        fields (strategy and core memory are runtime wiring, not state)."""
        return {
            f.name: getattr(self, f.name)
            for f in fields(self)
            if f.name not in _WIRING_FIELDS
        }

    def generative_methods(self) -> list[str]:
        """Deterministic tool: names of this agent's LLM-delegated methods."""
        return sorted(
            name
            for name, member in inspect.getmembers(type(self))
            if is_generative(member)
        )

    def _compile_call(
        self, method: Callable[..., Any], arguments: dict[str, Any]
    ) -> GenerativeCall:
        """Compile one generative invocation into an auditable payload."""
        doc = inspect.getdoc(type(self)) or ""
        return_type = get_type_hints(method).get("return", Any)
        return GenerativeCall(
            agent_name=type(self).__name__,
            method_name=method.__name__,
            system_prompt=doc.strip(),
            instruction=(inspect.getdoc(method) or "").strip(),
            arguments=arguments,
            state=self.snapshot_state(),
            return_type=return_type,
            core_memory=self.core_memory.render() if self.core_memory else "",
            repo_map=self.repo_map.render() if self.repo_map else "",
        )
