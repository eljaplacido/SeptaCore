"""The boundary between the certifier and the kernel (SPEC-0017).

Two things have shared one package since the day this repository was written,
and two measurements told them apart: the certifier beats a binary gate
(AgentLab exp 48), and the kernel's deficit is the document it sends (exp 50).
The component with evidence for it should not ship inside the component with
evidence against it.

The older reason survives even if both results are later overturned: a
certifier that imports the kernel cannot be installed without a model client,
and `septacore init` promises a project no new dependencies.

This module is **data plus a static scan**, deliberately. It imports nothing
from either set, so it can be the thing that judges both.

Gate entry point::

    python -m septacore.planes
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path

#: SP-2: the verification plane. Nothing here may reach the kernel.
CERTIFIER: tuple[str, ...] = (
    "__init__",
    "adopt",
    "beads",
    "cli",
    "delivery",
    "figures",
    "gate",
    "memory",
    "mutation",
    "planes",
    "repo",
    "repomap",
    "skills",
    "traceability",
)

#: SP-2: the execution plane. May read the certifier's *files*; see septa-161
#: for why it may still render them into a payload, and until when.
KERNEL: tuple[str, ...] = (
    "agents.__init__",
    "agents.base",
    "agents.triage",
    "strategies",
)

_PACKAGE = ("src", "septacore")


@dataclass(frozen=True)
class ModuleImport:
    """SP-1: *module* imported *imports*, and both are inside this package."""

    module: str
    imports: str


def module_names(root: Path) -> tuple[str, ...]:
    """Every module under `src/septacore`, dotted, `__pycache__` excluded."""
    package = root.joinpath(*_PACKAGE)
    if not package.is_dir():
        return ()
    names: list[str] = []
    for path in sorted(package.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(package).with_suffix("")
        names.append(".".join(rel.parts))
    return tuple(names)


def unassigned_modules(root: Path) -> tuple[str, ...]:
    """SP-2: modules belonging to neither set.

    Failing on these rather than defaulting them is the point. A module that
    silently lands in the certifier set is a dependency nobody chose, and a
    module that silently lands in the kernel set is a rule that stops applying.
    """
    declared = set(CERTIFIER) | set(KERNEL)
    return tuple(n for n in module_names(root) if n not in declared)


def _imported_septacore_modules(source: str) -> set[str]:
    """Every `septacore.X` this source reaches, at any depth.

    `ast.walk` rather than a scan of `tree.body`: the edge SP-1 was written for
    was a deferred import *inside a function*, which a module-header scan does
    not see. That is the same shape as SPEC-0019 DL-2's module-level skip.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        # A file that does not parse contributes no claims. TR-7 takes the
        # same position, and the lint stage is what fails on it.
        return set()

    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.startswith("septacore"):
                found.add(node.module.removeprefix("septacore").lstrip("."))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("septacore"):
                    found.add(alias.name.removeprefix("septacore").lstrip("."))
    return {name for name in found if name}


def _owning_module(name: str, declared: tuple[str, ...]) -> str | None:
    """`agents.triage` is kernel; so is `agents` itself via `agents.__init__`."""
    if name in declared:
        return name
    if f"{name}.__init__" in declared:
        return f"{name}.__init__"
    return None


def certifier_violations(root: Path) -> tuple[ModuleImport, ...]:
    """SP-1: every import from a certifier module into a kernel module.

    One direction only. The kernel importing the certifier is a separate edge
    with a separate requirement and a stated reason for still being open
    (septa-161), and a stage that failed on it today would fail on the tree it
    is being added to.
    """
    package = root.joinpath(*_PACKAGE)
    violations: list[ModuleImport] = []
    for name in module_names(root):
        if name not in CERTIFIER:
            continue
        path = package.joinpath(*name.split(".")).with_suffix(".py")
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for imported in sorted(_imported_septacore_modules(source)):
            owner = _owning_module(imported, KERNEL)
            if owner is not None:
                violations.append(ModuleImport(name, imported))
    return tuple(violations)


def report_lines(root: Path) -> tuple[list[str], int]:
    """The stage's output and its exit code, so a test needs no subprocess."""
    stray = unassigned_modules(root)
    if stray:
        return ([
            "[planes] RED - module(s) in neither the certifier nor the kernel set:",
            *[f"    {name}" for name in stray],
            "  Assign each in septacore.planes. A module in neither is a "
            "boundary nobody decided.",
        ], 1)

    violations = certifier_violations(root)
    if violations:
        return ([
            "[planes] RED - the certifier imports the kernel:",
            *[f"    {v.module} imports {v.imports}" for v in violations],
            "  The certifier must install without a model client (SP-1).",
        ], 1)

    total = len(module_names(root))
    if total == 0:
        # GT-6: a zero denominator is an absence, never a success.
        return (["[planes] NOT MEASURED - no modules found under src/septacore"], 1)

    # Report what is PRESENT, not what is declared. Under SP-3 the kernel may
    # legitimately be absent, and printing its declared size then would be a
    # count of a tuple in this file rather than of the tree under verification.
    present = set(module_names(root))
    certifier_here = len(present & set(CERTIFIER))
    kernel_here = len(present & set(KERNEL))
    kernel_note = (
        f"{kernel_here} kernel" if kernel_here
        else "kernel absent, which SP-3 permits"
    )
    return ([
        f"[planes] GREEN - {certifier_here} certifier and {kernel_note}, "
        f"no certifier-to-kernel import"
    ], 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args(argv)

    lines, code = report_lines(Path(args.root).resolve())
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
