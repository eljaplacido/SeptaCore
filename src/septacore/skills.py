"""Skill integrity gate (SPEC-0010, GT-4/GT-5).

`.pi/skills/` was the only artifact class no gate stage read, which is why it
was the only place drift went unnoticed: a triage table pointed at the
opposite of the correct action for two gate stages, and a cited `beads
create` command was missing two required flags.

This checks that a skill is well-formed and that everything it tells an agent
to run actually exists. It deliberately does not judge whether the advice is
correct - see the non-goals in SPEC-0010.

Gate entry point::

    python -m septacore.skills
"""

from __future__ import annotations

import argparse
import importlib.util
import re
from dataclasses import dataclass
from pathlib import Path

SKILLS_DIR = Path(".pi") / "skills"

# GT-5: the command forms a skill may cite.
MODULE_COMMAND = re.compile(r"python -m (?P<module>septacore\.[A-Za-z_][A-Za-z0-9_.]*)")
SCRIPT_COMMAND = re.compile(r"python (?P<script>scripts/[A-Za-z0-9_./-]+\.py)")


@dataclass(frozen=True)
class Skill:
    """One skill directory and its manifest."""

    name: str
    manifest: Path

    def text(self) -> str:
        return self.manifest.read_text(encoding="utf-8")

    def frontmatter(self) -> dict[str, str]:
        """GT-4: the leading `---` delimited key/value block.

        Parsed directly rather than with a YAML library: the manifest header
        is two flat string fields, and ADR-0001 buys a zero-dependency
        harness. A real YAML document here would be a spec change.
        """
        lines = self.text().splitlines()
        if not lines or lines[0].strip() != "---":
            return {}
        fields: dict[str, str] = {}
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, separator, value = line.partition(":")
            if separator:
                fields[key.strip()] = value.strip()
        return fields

    def cited_modules(self) -> set[str]:
        """GT-5: `python -m septacore.<module>` targets named in the manifest."""
        return {m.group("module") for m in MODULE_COMMAND.finditer(self.text())}

    def cited_scripts(self) -> set[str]:
        """GT-5: `python scripts/<file>` targets named in the manifest."""
        return {m.group("script") for m in SCRIPT_COMMAND.finditer(self.text())}


def discover(root: Path) -> list[Skill]:
    """Every skill directory under `.pi/skills/`, sorted by name."""
    base = root / SKILLS_DIR
    if not base.is_dir():
        return []
    return [
        Skill(name=entry.name, manifest=entry / "SKILL.md")
        for entry in sorted(base.iterdir())
        if entry.is_dir()
    ]


def _module_exists(dotted: str) -> bool:
    try:
        return importlib.util.find_spec(dotted) is not None
    except (ImportError, AttributeError, ValueError):
        return False


def violations(root: Path) -> list[str]:
    """GT-4/GT-5: human-readable integrity violations, empty when sound."""
    found: list[str] = []
    for skill in discover(root):
        if not skill.manifest.is_file():
            found.append(f"{skill.name}: no SKILL.md manifest")
            continue

        fields = skill.frontmatter()
        for required in ("name", "description"):
            if not fields.get(required):
                found.append(f"{skill.name}: frontmatter is missing {required!r}")
        declared = fields.get("name")
        if declared and declared != skill.name:
            found.append(
                f"{skill.name}: frontmatter name {declared!r} does not match "
                f"its directory {skill.name!r}"
            )

        for module in sorted(skill.cited_modules()):
            if not _module_exists(module):
                found.append(f"{skill.name}: cites `python -m {module}`, which does not exist")
        for script in sorted(skill.cited_scripts()):
            if not (root / script).is_file():
                found.append(f"{skill.name}: cites `python {script}`, which does not exist")
    return found


def main(argv: list[str] | None = None) -> int:
    """Gate entry point: fail when any skill is malformed or cites a
    command that does not exist."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    skills = discover(root)
    if not skills:
        # GT-6: a stage that measured nothing has anchored nothing.
        print(f"[skills] NOT MEASURED - no skills found under {SKILLS_DIR}")
        return 1
    found = violations(root)
    for violation in found:
        print(f"[skills] RED - {violation}")
    if not found:
        print(f"[skills] GREEN - {len(skills)} skills well-formed")
    return 1 if found else 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
