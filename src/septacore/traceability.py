"""Specification-to-test traceability gate (SPEC-0007).

Every EARS requirement declared in ``specs/`` must be referenced by at least
one test. An unreferenced requirement is a specification nobody verifies,
which reads identically to one that is verified - drift wearing the face of
authority.

Gate entry point::

    python -m septacore.traceability
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

# TR-1: a declaration looks like `- **RM-3 (Ubiquitous):** ...`
DECLARATION = re.compile(r"^- \*\*(?P<id>[A-Z]{2,4}-\d+)\s*\(", re.MULTILINE)


@dataclass(frozen=True)
class Traceability:
    """Deterministic map from declared requirements to their test coverage."""

    root: Path

    def requirements(self) -> dict[str, Path]:
        """TR-1: every declared EARS identifier and the spec declaring it."""
        declared: dict[str, Path] = {}
        for document in sorted((self.root / "specs").glob("*.md")):
            text = document.read_text(encoding="utf-8")
            for match in DECLARATION.finditer(text):
                declared.setdefault(match.group("id"), document)
        return declared

    def referenced(self) -> set[str]:
        """TR-2: identifiers mentioned anywhere under tests/."""
        declared = self.requirements()
        if not declared:
            return set()
        matchers = {
            identifier: re.compile(_reference_pattern(identifier), re.IGNORECASE)
            for identifier in declared
        }
        corpus = "\n".join(
            source.read_text(encoding="utf-8")
            for source in sorted((self.root / "tests").rglob("*.py"))
        )
        return {
            identifier
            for identifier, matcher in matchers.items()
            if matcher.search(corpus)
        }

    def unreferenced(self) -> dict[str, Path]:
        """TR-3: declared requirements that no test mentions."""
        covered = self.referenced()
        return {
            identifier: document
            for identifier, document in self.requirements().items()
            if identifier not in covered
        }


def _reference_pattern(identifier: str) -> str:
    """TR-2/TR-5: accept `PS-2`, `PS_2`, `ps2`; reject `PS-20` and `xps2`.

    A plain ``\\b`` cannot be used: the conventional form ``test_ps2_x``
    embeds the identifier between underscores, which are word characters.
    """
    prefix, _, number = identifier.partition("-")
    return rf"(?<![A-Za-z0-9]){re.escape(prefix)}[-_]?{number}(?![0-9])"


def _sort_key(identifier: str) -> tuple[str, int]:
    prefix, _, number = identifier.partition("-")
    return prefix, int(number)


def main(argv: list[str] | None = None) -> int:
    """Gate entry point: fail when any requirement is unverified."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args(argv)

    traceability = Traceability(root=Path(args.root).resolve())
    total = len(traceability.requirements())
    orphans = traceability.unreferenced()
    covered = total - len(orphans)

    if orphans:
        print(f"[traceability] RED - {covered}/{total} requirements verified")
        for identifier in sorted(orphans, key=_sort_key):
            print(f"  {identifier} declared in specs/{orphans[identifier].name} "
                  "is referenced by no test")
        return 1

    print(f"[traceability] GREEN - {covered}/{total} requirements verified")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
