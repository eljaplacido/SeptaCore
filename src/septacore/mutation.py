"""The mutation gate (SPEC-0008).

Every claim this harness makes rests on its tests, and "bound to a test" has
twice failed to mean "correct" -- in the direction of green. DG-14 had to be
written although DG-4, DG-5 and DG-6 were all tested; DG-15 and DG-16 had to
be written although PS-11 had taught the same lesson.

Each mutant here is a hypothesis with a name: *if this rule were implemented
the obvious wrong way, would anything notice?* A survivor is worth more
attention than a failing test, because the rule is in the specification, in
the code, and in a test, and none of the three is holding.

Usage:

    septacore mutants           # apply the catalog, report killed and survived
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

# The tests that name a requirement, by SPEC-0007's convention: DG-14 ->
# test_dg14_*. That convention is what makes MU-3's question precise.
TestRunner = Callable[[str], int]


class MutantNotFound(RuntimeError):
    """MU-6: the catalog has drifted from the code it describes."""


@dataclass(frozen=True)
class Mutant:
    """MU-1: one claim about one rule."""

    requirement: str
    path: str
    old: str
    new: str
    note: str
    # MU-8: platforms (os.name values) where this mutant is KILLABLE. Empty
    # means everywhere. A mutant that is equivalent here is not evidence of a
    # weak test, and treating it as one would delete a guarantee that holds
    # elsewhere to make this run green.
    platforms: tuple[str, ...] = ()

    def applicable_here(self) -> bool:
        return not self.platforms or os.name in self.platforms


@dataclass(frozen=True)
class Verdict:
    mutant: Mutant
    killed: bool
    applicable: bool = True


# --- The catalog ------------------------------------------------------------
#
# Scoped to the honesty rules the plateau rests on (ADR-0009 P-12), not to the
# whole codebase. Each entry is the obvious wrong implementation of one rule.

GATE = "src/septacore/gate.py"
REPO = "src/septacore/repo.py"

CATALOG: tuple[Mutant, ...] = (
    Mutant(
        requirement="DG-4", path=GATE,
        old="        return all((root / required).exists() for required in self.requires)",
        new="        return True",
        note="applicability always holds, so a step runs against absent paths",
    ),
    Mutant(
        requirement="DG-8", path=GATE,
        old="        if resolved is None:",
        new="        if False:",
        note="a missing toolchain is treated as a defect in the code under test",
    ),
    Mutant(
        requirement="DG-26", path=GATE,
        old="    if _names_a_path(name):",
        new="    if False:",
        note="a written-down path goes through PATH again, so the gate launches "
             "the harness's interpreter while reporting the project's (septa-159)",
    ),
    Mutant(
        requirement="DG-27", path=GATE,
        old="            return None",
        new="            return shutil.which(Path(name).name)",
        note="an absent declared path falls back to a PATH lookup on its "
             "basename, so a different file is launched under the declared name",
    ),
    Mutant(
        requirement="DG-10", path=GATE,
        old="    for layout in VENV_LAYOUTS:",
        new="    for layout in ():",
        note="no project interpreter is ever found, so the harness's is used",
    ),
    Mutant(
        requirement="DG-12", path=GATE,
        old='    if len(argv) < 3 or argv[1] != "-m":\n        return True',
        new='    if len(argv) < 3 or argv[1] != "-m":\n        return True\n    return False',
        note="every module failure is classified as could-not-measure",
    ),
    Mutant(
        requirement="DG-14", path=GATE,
        old="        if not self.declared and self.skipped:",
        new="        if False and self.skipped:",
        note="built-ins that only partly fit report GREEN again",
    ),
    Mutant(
        requirement="DG-15", path=GATE,
        old="        workdir = root / step.cwd\n        if not workdir.is_dir():",
        new="        workdir = root / step.cwd\n        if False:",
        note="a moved cwd raises out of the gate instead of reporting",
    ),
    Mutant(
        requirement="DG-16", path=GATE,
        old="        argv = [resolved, *step.argv[1:]]",
        new="        argv = list(step.argv)",
        note="the bare name is launched, so a PATHEXT shim cannot start",
        # MU-8: the gap between resolvable and launchable is PATHEXT's. On
        # POSIX the two agree and the mutation is unobservable.
        platforms=("nt",),
    ),
    Mutant(
        requirement="DG-17", path=GATE,
        old=(
            '        return self.exit_map.get(str(code), '
            '"passed" if code == 0 else "failed")'
        ),
        new='        return "passed" if code == 0 else "failed"',
        note="a wrapped gate's own exit contract is flattened again",
    ),
    Mutant(
        requirement="DG-18", path=GATE,
        old=(
            '        return self.exit_map.get(str(code), '
            '"passed" if code == 0 else "failed")'
        ),
        new='        return self.exit_map.get(str(code), "passed")',
        note="an unmapped non-zero exit is treated as success",
    ),
    Mutant(
        requirement="DG-19", path=GATE,
        old='        f"{unmeasured} could not measure"',
        new='        ""',
        note="the could-not-measure bucket vanishes from the summary again",
    ),
    Mutant(
        requirement="DG-20", path=GATE,
        old="                timeout=step.timeout,  # DG-20",
        new="                timeout=None,",
        note="a hung step hangs the gate forever with no verdict",
    ),
    Mutant(
        requirement="DG-21", path=GATE,
        old="        if unknown:",
        new="        if False:",
        note="an unimplemented key is silently discarded again",
    ),
    Mutant(
        requirement="DG-22", path=GATE,
        old=(
            '            if result.status == "failed" '
            'and result.step.kind == "blocking":'
        ),
        new='            if False and result.step.kind == "blocking":',
        note="one missing tool masks a genuine RED again",
    ),
    Mutant(
        requirement="DG-23", path=GATE,
        old="        return max(0.0, self.wall_seconds - self.step_seconds)",
        new="        return 0.0",
        note="the harness reports zero overhead however long it took",
    ),
    Mutant(
        requirement="PO-13", path=REPO,
        old="    if any(_exists_exactly(root, marker) for marker in INSTALLED_MARKERS):",
        new="    if True:",
        note="every repository counts as governed, installed or not",
    ),
    Mutant(
        requirement="PO-14", path=REPO,
        old="        if part not in names:\n            return False",
        new="        if not (current / part).exists():\n            return False",
        note="marker matching becomes case-insensitive again on NTFS",
        # MU-8: needs a case-insensitive filesystem to be observable at all.
        # On a case-sensitive one, comparing against the name on disk and
        # asking exists() are the same question.
        platforms=("nt",),
    ),
)


def covered_requirements(catalog: Iterable[Mutant]) -> set[str]:
    """MU-5: which rules this catalog actually attacks."""
    return {mutant.requirement for mutant in catalog}


def _slug(requirement: str) -> str:
    """MU-3: `DG-14` -> `dg14`, the form SPEC-0007's test names use."""
    return requirement.replace("-", "").lower()


def _pytest_runner(root: Path) -> TestRunner:
    def run(slug: str) -> int:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-k", slug, "-q", "--no-header"],
            cwd=root, check=False, capture_output=True, stdin=subprocess.DEVNULL,
        )
        return completed.returncode

    return run


def run_catalog(
    catalog: Sequence[Mutant], root: Path, runner: TestRunner
) -> list[Verdict]:
    """Apply each mutant, ask its requirement's tests, and always restore."""
    verdicts: list[Verdict] = []
    for mutant in catalog:
        if not mutant.applicable_here():  # MU-8
            verdicts.append(Verdict(mutant=mutant, killed=False, applicable=False))
            continue
        target = root / mutant.path
        original = target.read_text(encoding="utf-8")
        if mutant.old not in original:
            # MU-6: a mutant that cannot be applied would otherwise be counted
            # as killed, because the tests fail for the wrong reason -- or pass.
            raise MutantNotFound(
                f"{mutant.requirement}: text not found in {mutant.path}. "
                "The catalog has drifted from the code it describes"
            )
        try:
            # MU-2: restored in `finally`, so an interrupted or exploding run
            # cannot leave the tree dirty. A harness that can is one nobody
            # runs twice.
            target.write_text(original.replace(mutant.old, mutant.new, 1), encoding="utf-8")
            killed = runner(_slug(mutant.requirement)) != 0
        finally:
            target.write_text(original, encoding="utf-8")
        verdicts.append(Verdict(mutant=mutant, killed=killed))
    return verdicts


def main(
    argv: list[str] | None = None,
    *,
    root: Path | None = None,
    catalog: Sequence[Mutant] | None = None,
    runner: TestRunner | None = None,
    quiet: bool = False,
) -> int:
    """`septacore mutants` (SPEC-0008)."""
    import argparse

    from septacore.repo import resolve_root

    if root is None:
        parser = argparse.ArgumentParser(description="Run the mutant catalog.")
        parser.add_argument("--repo", default=None, help="repository to mutate")
        args = parser.parse_args(argv)
        root = resolve_root(args.repo)

    entries = CATALOG if catalog is None else catalog
    execute = _pytest_runner(root) if runner is None else runner

    say = (lambda _: None) if quiet else print
    say(f"[mutants] repository: {root}")
    say(f"[mutants] {len(entries)} mutant(s) over the honesty rules")

    verdicts = run_catalog(entries, root=root, runner=execute)

    survivors = [v for v in verdicts if v.applicable and not v.killed]
    skipped = [v for v in verdicts if not v.applicable]
    for verdict in verdicts:
        if not verdict.applicable:
            mark = "N/A     "
        else:
            mark = "killed  " if verdict.killed else "SURVIVED"
        say(f"[mutants] {mark} {verdict.mutant.requirement}: {verdict.mutant.note}")
    if skipped:
        say(
            f"[mutants] {len(skipped)} equivalent on {os.name} and not "
            "evidence of a weak test (MU-8)"
        )

    # MU-5: a score over a catalog that omits half the rules is GT-6's zero
    # denominator wearing a percentage, so the blind spots are named.
    attacked = covered_requirements(entries)
    unattacked = sorted(_declared_requirements(root) - attacked)
    if unattacked:
        say(f"[mutants] no mutant for {len(unattacked)}: {', '.join(unattacked)}")

    if survivors:
        say(
            f"[mutants] RED - {len(survivors)} of {len(verdicts)} survived. A "
            "surviving mutant is a rule that reads correct and is not"
        )
        return 1
    ran = [v for v in verdicts if v.applicable]
    say(f"[mutants] GREEN - {len(ran)}/{len(ran)} killed")
    return 0


def _declared_requirements(root: Path) -> set[str]:
    """The honesty surface this catalog is measured against (MU-5)."""
    try:
        from septacore.traceability import Traceability

        declared = set(Traceability(root=root).requirements())
    except Exception:  # pragma: no cover - a foreign tree without specs
        return set()
    return {r for r in declared if r.startswith(("DG-", "GT-"))}


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
