"""Bounded curated core memory (SPEC-0002, Plane 3 Level 1 tier).

Hermes-style always-on profile memory: two hard-capped markdown manifests
at the repository root whose rendered block anchors every generative call.
Deterministic module — the gate runs ``python -m septacore.memory`` (CM-5).
"""

from __future__ import annotations

import argparse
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

    def missing(self) -> list[str]:
        """CM-7: declared manifests that do not exist at the root."""
        return [name for name in sorted(self.caps) if not (self.root / name).is_file()]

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


def main(argv: list[str] | None = None) -> int:
    """CM-5/CM-7: gate entry point. Exit 0 only if every manifest exists and
    is within its cap. The floor matters as much as the ceiling: an absent
    anchor is indistinguishable from an empty one at the prompt.

    PO-12: the root is a parameter. Reading the process working directory
    here made `septacore memory --repo X` print X and then report on a
    different repository entirely.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args(argv)
    memory = CoreMemory(root=Path(args.root).resolve())
    problems = [
        f"{name} is missing; the always-on anchor cannot silently vanish"
        for name in memory.missing()
    ]
    problems += memory.validate()
    if not problems and not any(c.strip() for c in memory.manifests().values()):
        # GT-6: present-but-blank manifests satisfy the cap and anchor nothing.
        print("[core-memory] NOT MEASURED - every manifest is empty")
        return 1
    for problem in problems:
        print(f"[core-memory] RED - {problem}")
    if not problems:
        print("[core-memory] GREEN - manifests within caps")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
