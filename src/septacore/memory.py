"""Bounded curated core memory (SPEC-0002, Plane 3 Level 1 tier).

Hermes-style always-on profile memory: two hard-capped markdown manifests
at the repository root whose rendered block anchors every generative call.
Deterministic module — the gate runs ``python -m septacore.memory`` (CM-5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# CM-1: caps are constitutional constants, not configuration.
MANIFEST_CAPS: dict[str, int] = {
    "MEMORY.md": 4000,
    "USER.md": 2000,
}


class CoreMemoryOverflowError(RuntimeError):
    """A manifest exceeds its hard cap; oversized content is never injected."""


@dataclass
class CoreMemory:
    """Typed access to the bounded core memory manifests."""

    root: Path
    caps: dict[str, int] = field(default_factory=lambda: dict(MANIFEST_CAPS))

    def manifests(self) -> dict[str, str]:
        """CM-3: contents of the manifests that exist (absent files omitted)."""
        contents: dict[str, str] = {}
        for name in self.caps:
            path = self.root / name
            if path.is_file():
                contents[name] = path.read_text(encoding="utf-8")
        return contents

    def validate(self) -> list[str]:
        """CM-4: human-readable violations (file, actual size, cap)."""
        return [
            f"{name}: {len(content)} characters exceeds the {self.caps[name]} cap"
            for name, content in self.manifests().items()
            if len(content) > self.caps[name]
        ]

    def render(self) -> str:
        """CM-2/CM-4: the prompt block injected into every generative call.

        Raises CoreMemoryOverflowError if any manifest is over its cap.
        """
        violations = self.validate()
        if violations:
            raise CoreMemoryOverflowError("; ".join(violations))
        sections = [
            f"## Core memory ({name})\n\n{content.strip()}"
            for name, content in self.manifests().items()
        ]
        return "\n\n".join(sections)


def main() -> int:
    """CM-5: gate entry point. Exit 0 if manifests are within caps."""
    violations = CoreMemory(root=Path.cwd()).validate()
    for violation in violations:
        print(f"[core-memory] RED - {violation}")
    if not violations:
        print("[core-memory] GREEN - manifests within caps")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
