"""Typed agent classes (NOOA object-oriented pattern).

Every agent in SeptaCore is a strongly typed Python class:

- state        -> typed dataclass fields on the instance
- deterministic tools -> standard methods with full annotations
- generative loops    -> ``@generative`` methods with ellipsis bodies,
                         prompts derived from docstrings

See AGENTS.md, Article II.
"""

from septacore.agents.base import (
    GenerativeCall,
    LLMStrategy,
    MissingStrategyError,
    SeptaAgent,
    generative,
)
from septacore.agents.triage import TaskPlan, TriageAgent

__all__ = [
    "GenerativeCall",
    "LLMStrategy",
    "MissingStrategyError",
    "SeptaAgent",
    "TaskPlan",
    "TriageAgent",
    "generative",
]
