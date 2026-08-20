"""Adoption: turn a repository into a governed one (SPEC-0013).

`septacore init` reads a great deal, writes one file, and refuses rather than
guess. The asymmetry is deliberate. Writing `.septacore.json` REPLACES the
built-in steps (DG-1), so a declaration that fits badly is worse than none at
all: it converts DG-14's honest NOT MEASURED into a green line.

What this command must never become is a generator that writes a constitution,
a specs directory and two memory manifests into somebody's repository. That
would not adopt the harness into the project; it would adopt the project into
the harness (ADR-0009, Decision 4).
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from septacore.gate import (
    CENSUS_LANGUAGES,
    DECLARATION,
    Step,
    census,
    expected_interpreter,
    project_interpreter,
)

EXIT_OK = 0
EXIT_BLOCKED = 1
EXIT_CANNOT_ADOPT = 2

LEDGER = Path(".beads") / "issues.jsonl"

# IN-6: a project's own verification command, in the order we trust it. A
# committed wrapper script outranks everything because the project wrote it to
# be the entry point; a configured tool is the last resort.
WRAPPERS = (
    "scripts/verify.sh",
    "scripts/check.sh",
    "scripts/ci.sh",
    "verify.sh",
    "check.sh",
)


@dataclass(frozen=True)
class Emitted:
    """One step, and the committed file it was transcribed from (IN-7)."""

    step: Step
    source: str


@dataclass
class Plan:
    """What adoption would do, before it does any of it."""

    root: Path
    steps: list[Emitted] = field(default_factory=list)
    census: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def covered(self) -> set[str]:
        """IN-14: languages an emitted step actually touches.

        Computed from the tool being run rather than by matching substrings of
        argv, which is how DG-9 reports Python as covered on every run merely
        because the interpreter path contains the word (septa-98).
        """
        languages: set[str] = set()
        for emitted in self.steps:
            joined = " ".join(emitted.step.argv).lower()
            if any(tool in joined for tool in ("ruff", "pytest", "mypy", "python")):
                languages.add("Python")
            if any(tool in joined for tool in ("tsc", "typecheck", "eslint", "vitest")):
                languages.update({"TypeScript", "JavaScript"})
            if "verify" in joined or "check.sh" in joined or "task" in joined:
                # A wrapper runs whatever the project put in it; claiming a
                # language for it would be inventing knowledge we do not have.
                languages.add("(wrapper: unknown)")
        return languages


def _interpreter(root: Path) -> str:
    """DG-10 at adoption time.

    The declaration must not bake in whichever interpreter the harness happened
    to be installed in, so this resolves the project's own -- and where there
    is none yet, names the path one would occupy rather than substituting ours.
    """
    resolved = project_interpreter(root)
    target = resolved if resolved is not None else expected_interpreter(root)
    return target.relative_to(root).as_posix()


def _has(root: Path, *names: str) -> str | None:
    for name in names:
        if (root / name).exists():
            return name
    return None


def _pyproject_says(root: Path, needle: str) -> bool:
    config = root / "pyproject.toml"
    if not config.is_file():
        return False
    return needle in config.read_text(encoding="utf-8", errors="replace")


def plan_adoption(root: Path) -> Plan:
    """IN-3: decide everything from committed configuration, running nothing."""
    plan = Plan(root=root, census=census(root))

    wrapper = _has(root, *WRAPPERS)
    if wrapper is not None:
        # IN-6/IN-7: transcribed, not invented -- the project wrote this script
        # to be its entry point, so wrapping it borrows its rigour.
        plan.steps.append(Emitted(
            Step("verify", ("bash", wrapper), requires=(wrapper,)),
            source=wrapper,
        ))
        plan.notes.append(
            f"{wrapper} is this project's own gate; its exit codes beyond 0/1 "
            "may need an exit_map (SPEC-0012 DG-17)"
        )
        return plan

    taskfile = _has(root, "Taskfile.yml", "Taskfile.yaml")
    if taskfile is not None:
        text = (root / taskfile).read_text(encoding="utf-8", errors="replace")
        for target in ("check", "verify", "all", "test"):
            if re.search(rf"^\s{{2}}{target}:", text, re.M):
                plan.steps.append(Emitted(
                    Step(target, ("task", target), requires=(taskfile,)),
                    source=taskfile,
                ))
                return plan

    makefile = _has(root, "Makefile")
    if makefile is not None:
        text = (root / makefile).read_text(encoding="utf-8", errors="replace")
        for target in ("check", "verify", "test"):
            if re.search(rf"^{target}:", text, re.M):
                plan.steps.append(Emitted(
                    Step(target, ("make", target), requires=(makefile,)),
                    source=makefile,
                ))
                return plan

    package = root / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(
                package.read_text(encoding="utf-8", errors="replace")
            ).get("scripts", {})
        except json.JSONDecodeError:
            scripts = {}
        for target in ("check", "verify", "test", "typecheck"):
            if target in scripts:
                plan.steps.append(Emitted(
                    Step(target, ("npm", "run", target), requires=("package.json",)),
                    source="package.json",
                ))

    # IN-6 last resort: the canonical invocation of a tool the project has
    # CONFIGURED. Configuration is the licence; absent it, we invent nothing.
    python = _interpreter(root)
    if _pyproject_says(root, "[tool.ruff]") or _has(root, "ruff.toml", ".ruff.toml"):
        plan.steps.append(Emitted(
            Step("lint", (python, "-m", "ruff", "check", "."),
                 requires=("pyproject.toml",)),
            source="pyproject.toml",
        ))
    if (root / "tests").is_dir() or _pyproject_says(root, "[tool.pytest"):
        plan.steps.append(Emitted(
            Step("tests", (python, "-m", "pytest"), requires=("tests",)),
            source="pyproject.toml" if (root / "pyproject.toml").is_file() else "tests",
        ))
    return plan


#: IN-15: exit contracts of tools `init` chooses itself, transcribed from their
#: documentation. Only codes that differ from the default belong here -- 0 is
#: passed and any other code is failed unless this says otherwise (DG-18).
#:
#: pytest: 1 tests failed, 2 interrupted, 3 internal error, 4 usage error,
#: 5 no tests collected. Everything from 2 up means the suite never delivered a
#: verdict, and 5 is GT-6's zero denominator arriving through an exit code.
#:
#: A tool absent from this table gets no map. Guessing a contract for somebody
#: else's wrapper script is the confident falsehood P-5 forbids, and IN-6/IN-7
#: already draw that line for a project's own gate.
KNOWN_EXIT_CONTRACTS: dict[str, dict[str, str]] = {
    "pytest": {
        "2": "could-not-measure",
        "3": "could-not-measure",
        "4": "could-not-measure",
        "5": "could-not-measure",
    },
}


def known_exit_map(step: Step) -> dict[str, str]:
    """IN-15: the documented contract of the tool this step runs, if known.

    Keys on `-m <tool>` and on a bare tool name, which is how `init` writes the
    steps it derives. It deliberately does not scan the whole argv: a step that
    merely *mentions* pytest inside a wrapper is not a step whose exit codes are
    pytest's, and DG-9 already records what substring matching over argv costs.
    """
    argv = step.argv
    tool: str | None = None
    if len(argv) >= 3 and argv[1] == "-m":
        tool = argv[2]
    elif argv:
        tool = Path(argv[0]).name.removesuffix(".exe")
    return dict(KNOWN_EXIT_CONTRACTS.get(tool or "", {}))


def render(plan: Plan) -> str:
    """IN-8: bytes that are a pure function of the tree.

    Fixed key order, no timestamp, no username, no absolute path, no harness
    version -- so two runs on the same tree produce the same file, and a diff
    means something actually changed.
    """
    steps = []
    for emitted in plan.steps:
        step: dict[str, object] = {
            "name": emitted.step.name,
            "argv": list(emitted.step.argv),
        }
        if emitted.step.cwd != ".":
            step["cwd"] = emitted.step.cwd
        if emitted.step.kind != "blocking":
            step["kind"] = emitted.step.kind
        if emitted.step.requires:
            step["requires"] = list(emitted.step.requires)
        # IN-15: sorted, so IN-8's pure-function-of-the-tree property holds.
        contract = known_exit_map(emitted.step)
        if contract:
            step["exit_map"] = {k: contract[k] for k in sorted(contract)}
        steps.append(step)
    return json.dumps({"steps": steps}, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    """`septacore init` (SPEC-0013)."""
    import argparse

    from septacore.repo import resolve_root

    parser = argparse.ArgumentParser(description="Adopt the harness into a repository.")
    parser.add_argument("--repo", default=None, help="repository to adopt")
    parser.add_argument("--dry-run", action="store_true", help="print, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite a declaration")
    parser.add_argument("--with-ledger", action="store_true", help="also create .beads/")
    args = parser.parse_args(argv)

    # IN-2: deliberately NOT require_governed. PO-13 makes the declaration the
    # proof of installation and this is the command that writes it; a command
    # gated on its own output can never run.
    root = resolve_root(args.repo)
    print(f"[init] repository: {root}")  # IN-1

    plan = plan_adoption(root)

    if plan.census:
        print(f"[init] languages present - {_counts(plan.census)}")
    for emitted in plan.steps:
        print(f"[init] step {emitted.step.name}: "
              f"{' '.join(emitted.step.argv)}   (from {emitted.source})")
    for note in plan.notes:
        print(f"[init] note: {note}")

    # IN-9/IN-10: a declaration replaces the built-ins, so one that applies to
    # nothing is strictly worse than no declaration at all.
    applicable = [e for e in plan.steps if e.step.applicable(root)]
    if not applicable:
        print("[init] CANNOT ADOPT - found no verification command this project "
              "already owns, and no configured tool to fall back on. Nothing was "
              f"written. Add a {DECLARATION} by hand, or a wrapper script.")
        return EXIT_CANNOT_ADOPT

    # IN-14: an emitted step whose launcher is absent HERE is still the right
    # declaration -- it is committed and may run elsewhere -- but the operator
    # must hear it now rather than discover it as a could-not-measure later.
    for emitted in plan.steps:
        launcher = emitted.step.argv[0]
        if shutil.which(launcher) is None and not (root / launcher).exists():
            print(f"[init] warning: {launcher!r} is not on PATH here, so "
                  f"'{emitted.step.name}' will report could-not-measure until "
                  "it is installed")

    print(f"[init] covered by these steps - {', '.join(sorted(plan.covered))}")
    uncovered = sorted(set(plan.census) - plan.covered)
    if uncovered and "(wrapper: unknown)" not in plan.covered:
        print(f"[init] NOT covered - {', '.join(uncovered)}")

    payload = render(plan)
    target = root / DECLARATION

    if args.dry_run:  # IN-13
        print(f"[init] --dry-run, would write {DECLARATION}:")
        print(payload)
        return EXIT_OK

    if target.is_file():
        existing = target.read_text(encoding="utf-8")
        if existing == payload:  # IN-11
            print(f"[init] already adopted - {DECLARATION} is unchanged")
            return EXIT_OK
        if not args.force:  # IN-12
            print(f"[init] BLOCKED - {DECLARATION} exists with different content "
                  "and was NOT modified. Would have written:")
            print(payload)
            print("[init] pass --force to replace it")
            return EXIT_BLOCKED

    target.write_text(payload, encoding="utf-8")
    print(f"[init] wrote {DECLARATION} ({len(plan.steps)} step(s))")

    if args.with_ledger:  # IN-4
        ledger = root / LEDGER
        ledger.parent.mkdir(exist_ok=True)
        if not ledger.exists():
            ledger.write_text("", encoding="utf-8")
            print(f"[init] wrote {LEDGER.as_posix()} (empty)")

    print("[init] adopted. Run `septacore check` to see it.")
    return EXIT_OK


def _counts(counts: dict[str, int]) -> str:
    return ", ".join(f"{language}:{n}" for language, n in counts.items())


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())


# Keep the census table importable for callers that report coverage.
__all__ = ["CENSUS_LANGUAGES", "Emitted", "Plan", "main", "plan_adoption", "render"]
