"""Deterministic repository map (SPEC-0006).

Answers "what is in this repository and how do I run it" without inference,
without an index, and without a daemon. The rendered text is committed as
``llms.txt`` and injected into every generative call, so an agent plans
against real module names instead of plausible ones.

Gate entry point::

    python -m septacore.repomap --check   # fail if llms.txt is stale
    python -m septacore.repomap --write   # regenerate it
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path

LLMS_TXT = "llms.txt"
# RM-7: this text is un-evictable, injected into every call. Same discipline
# as core memory: bounded, and the bound is enforced by the gate.
MAX_CHARS = 4000

GATE_COMMAND = "python scripts/check.py"
LEDGER_COMMAND = "python -m septacore.beads {list|ready|create|close}"
REGENERATE_COMMAND = "python -m septacore.repomap --write"


class StaleMapError(RuntimeError):
    """llms.txt no longer matches the tree it describes (RM-6)."""


@dataclass(frozen=True)
class Entry:
    """One named item in the map: a module, a spec, or an ADR."""

    name: str
    purpose: str


@dataclass(frozen=True)
class RepoMap:
    """Deterministic view of the repository's structure (RM-1)."""

    root: Path

    def describes_this_repository(self) -> bool:
        """RM-9: is this a repository the map can honestly describe?"""
        return (self.root / "src" / "septacore").is_dir()

    def modules(self) -> list[Entry]:
        """RM-2: every module under src/septacore with its docstring summary."""
        package = self.root / "src" / "septacore"
        if not package.is_dir():
            raise UnmappableRepository(
                f"{self.root} has no src/septacore; this map describes only "
                "SeptaCore's own layout"
            )
        entries: list[Entry] = []
        for source in sorted(package.rglob("*.py")):
            relative = source.relative_to(package).with_suffix("")
            name = "/".join(relative.parts)
            if name.endswith("__init__"):
                name = name.rsplit("/", 1)[0] if "/" in name else name
            entries.append(Entry(name=name, purpose=_summary(source)))
        return entries

    def specifications(self) -> list[Entry]:
        """RM-3: every spec and ADR under specs/, by identifier and title."""
        entries: list[Entry] = []
        for document in sorted((self.root / "specs").rglob("*.md")):
            title = _first_heading(document)
            identifier, _, remainder = title.partition(":")
            if not identifier.startswith(("SPEC-", "ADR-")):
                continue
            entries.append(Entry(name=identifier.strip(), purpose=remainder.strip()))
        return entries

    def render(self) -> str:
        """RM-1/RM-4: the full map as deterministic markdown."""
        lines = [
            "# SeptaCore",
            "",
            "Agentic development harness at blueprint maturity Level 1.",
            "Governed by AGENTS.md: no functional change without a failing test",
            "first (Article I) and a spec plus bead behind it (Article III).",
            "",
            "## Commands",
            "",
            f"- Gate (lint, memory caps, map freshness, traceability, tests): `{GATE_COMMAND}`",
            f"- Work ledger: `{LEDGER_COMMAND}`",
            f"- Regenerate this file: `{REGENERATE_COMMAND}`",
            "",
            "## Modules (src/septacore/)",
            "",
        ]
        lines += [f"- `{e.name}` - {e.purpose}" for e in self.modules()]
        lines += ["", "## Specifications (specs/)", ""]
        lines += [f"- {e.name} - {e.purpose}" for e in self.specifications()]
        lines += [
            "",
            "## Conventions",
            "",
            "- Agents are typed dataclasses in `src/septacore/agents/`; `...` bodies",
            "  marked `@generative` delegate to an LLMStrategy, and the docstring is",
            "  the prompt.",
            "- Tests live in `tests/test_<topic>.py` and name the EARS requirement",
            "  id they encode; every id in `specs/` must be referenced by a test.",
            "- `history/` holds machine-generated artifacts and is git-ignored.",
            "",
        ]
        return "\n".join(lines)

    def path(self) -> Path:
        """RM-5: location of the committed rendering."""
        return self.root / LLMS_TXT

    def is_stale(self) -> bool:
        """RM-6: True when the committed rendering differs from a fresh one."""
        committed = self.path()
        if not committed.is_file():
            return True
        return committed.read_text(encoding="utf-8") != self.render()

    def write(self) -> Path:
        """RM-5: persist the rendering to llms.txt."""
        target = self.path()
        target.write_text(self.render(), encoding="utf-8")
        return target


class UnmappableRepository(RuntimeError):
    """RM-9/RM-10: the map cannot describe this repository truthfully."""


def _summary(source: Path) -> str:
    """First docstring line of a module, or a fallback naming the gap."""
    try:
        tree = ast.parse(source.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        # RM-10: a module that does not compile is a fact about the repository.
        # Summarising it as "unparseable module" maps a broken tree as a
        # healthy one, and the map is injected into every call thereafter.
        raise UnmappableRepository(f"{source} does not parse: {exc}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise UnmappableRepository(f"{source} cannot be read: {exc}") from exc
    doc = ast.get_docstring(tree)
    if not doc:
        return "undocumented module"
    return doc.strip().splitlines()[0].strip()


def _first_heading(document: Path) -> str:
    for line in document.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def main(argv: list[str] | None = None) -> int:
    """Gate entry point: --check verifies freshness and the cap."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if stale")
    mode.add_argument("--write", action="store_true", help="regenerate llms.txt")
    args = parser.parse_args(argv)

    repo_map = RepoMap(root=Path(args.root).resolve())

    # RM-9: refuse rather than emit a map of a repository that does not exist.
    if not repo_map.describes_this_repository():
        print(
            f"[repo-map] COULD NOT MEASURE - {repo_map.root} has no "
            "src/septacore/, and this map describes only SeptaCore's own "
            "layout. Nothing was written"
        )
        return 2

    if args.write:
        print(f"[repo-map] wrote {repo_map.write()}")
        return 0

    rendered = repo_map.render()
    if len(rendered) > MAX_CHARS:
        print(
            f"[repo-map] RED - map is {len(rendered)} chars, cap is {MAX_CHARS}; "
            "shorten module docstring summaries"
        )
        return 1
    if repo_map.is_stale():
        print(f"[repo-map] RED - {LLMS_TXT} is stale; run: {REGENERATE_COMMAND}")
        return 1
    print(f"[repo-map] GREEN - {LLMS_TXT} matches the tree ({len(rendered)} chars)")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
