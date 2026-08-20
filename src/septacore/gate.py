"""The declared gate (SPEC-0012).

Steps come from `.septacore.json` at the governed root when it exists, and
from built-in defaults otherwise. That is what lets one harness govern a
Python package, a TypeScript monorepo and a Terraform tree without any of
them being shaped like SeptaCore.

Two honesty rules carry the design:

* a step whose `requires` paths are absent is NOT APPLICABLE -- it does not
  run and does not count towards a pass (DG-4);
* a gate where nothing was applicable is NOT MEASURED, not green (DG-5).

Exit contract (DG-7), adopted from the operator's own verify.sh rather than
reinvented: 0 pass, 1 a blocking step failed, 2 could not measure, 3 an
advisory or ratchet step regressed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

DECLARATION = ".septacore.json"

EXIT_PASS = 0
EXIT_FAILED = 1
EXIT_COULD_NOT_MEASURE = 2
EXIT_REGRESSED = 3

# A sentinel exit code for "the gate killed it", distinct from any code a
# child could return.
TIMED_OUT = -1

KINDS = frozenset({"blocking", "advisory", "ratchet"})

# DG-20: a finite default, deliberately generous. A budget that kills honest
# work gets removed and takes the protection with it, so this is a guard
# against a hang rather than a performance policy. 30 minutes.
DEFAULT_TIMEOUT = 1800.0
# The DG-12 import probe is a question, not a workload; it must never be the
# thing that hangs.
PROBE_TIMEOUT = 60.0
# DG-17: the outcomes a declared exit_map may name.
OUTCOMES = frozenset({"passed", "failed", "could-not-measure", "regressed"})
# DG-21: every key the gate acts on. Anything else is either a typo or a
# feature that does not exist, and both must be said out loud.
KNOWN_STEP_KEYS = frozenset({
    "name", "argv", "cwd", "kind", "requires", "exit_map", "timeout",
})

# DG-9: extensions worth naming in the census. A language present here with
# no blocking step touching it is reported, never silently ignored.
CENSUS_LANGUAGES: dict[str, str] = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".go": "Go", ".rs": "Rust",
    ".java": "Java", ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
    ".sql": "SQL", ".tf": "Terraform", ".gd": "GDScript", ".sh": "Shell",
    ".ps1": "PowerShell",
}

IGNORED_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__",
    ".pytest_cache", ".ruff_cache", ".mypy_cache", "target", "vendor",
})


class DeclarationError(RuntimeError):
    """`.septacore.json` exists but cannot be used (DG-2)."""


@dataclass(frozen=True)
class Step:
    """One gate step."""

    name: str
    argv: tuple[str, ...]
    cwd: str = "."
    kind: str = "blocking"
    requires: tuple[str, ...] = ()
    # DG-17: how this step's own exit codes map onto the four outcomes. Keys
    # are exit codes as strings, because that is what JSON object keys are.
    exit_map: dict[str, str] = field(default_factory=dict)
    # DG-20: wall-clock budget in seconds. Never None -- an unbounded default
    # is how the hang survives a requirement written against it.
    timeout: float = DEFAULT_TIMEOUT

    def applicable(self, root: Path) -> bool:
        """DG-4: every required path must exist under the governed root."""
        return all((root / required).exists() for required in self.requires)

    def outcome(self, code: int) -> str:
        """DG-17/DG-18: what this step's exit code means.

        Undeclared, and for any code the map does not name, zero means passed
        and everything else means failed -- the gate does not infer a contract
        it was not told.
        """
        return self.exit_map.get(str(code), "passed" if code == 0 else "failed")


@dataclass(frozen=True)
class StepResult:
    step: Step
    status: str  # passed | failed | regressed | not-applicable | could-not-measure
    exit_code: int | None = None
    # DG-23: seconds this step itself took, so the harness's cost can be told
    # apart from the cost of the work it runs.
    duration: float = 0.0


@dataclass
class GateReport:
    """What the gate did, in enough detail that narrowing is visible."""

    root: Path
    results: list[StepResult] = field(default_factory=list)
    census: dict[str, int] = field(default_factory=dict)
    # DG-14: did the repository declare these steps, or are they the built-in
    # guess? A guess that fits partly cannot support a verdict about the whole
    # project; a declaration can, because the project wrote down what matters.
    declared: bool = True
    # DG-23: total wall clock for the whole run, set by run().
    wall_seconds: float = 0.0

    @property
    def step_seconds(self) -> float:
        """DG-23: the cost of the work, which the project would pay anyway."""
        return sum(r.duration for r in self.results)

    @property
    def overhead_seconds(self) -> float:
        """DG-23: the harness's OWN cost -- everything that is not a step.

        ADR-0008 pre-registers this under 500 ms at any repository size, and
        ADR-0009 P-6 makes it a plateau criterion. It was unbackable until the
        quantity existed.
        """
        return max(0.0, self.wall_seconds - self.step_seconds)

    @property
    def ran(self) -> list[StepResult]:
        return [
            r for r in self.results
            if r.status in {"passed", "failed", "regressed"}
        ]

    @property
    def skipped(self) -> list[StepResult]:
        return [r for r in self.results if r.status == "not-applicable"]

    @property
    def unmeasured(self) -> list[StepResult]:
        """DG-19: the bucket that used to vanish from the summary."""
        return [r for r in self.results if r.status == "could-not-measure"]

    def exit_code(self) -> int:
        """DG-5/DG-7/DG-22: the contract, in precedence order."""
        # DG-22: a real RED first. "Your code is wrong" is both more certain
        # and more actionable than "something else could not be checked", and
        # reporting the weaker fact hides the stronger one.
        for result in self.results:
            if result.status == "failed" and result.step.kind == "blocking":
                return EXIT_FAILED
        if any(r.status == "could-not-measure" for r in self.results):
            return EXIT_COULD_NOT_MEASURE
        if not self.ran:
            return EXIT_COULD_NOT_MEASURE
        if any(r.status == "failed" for r in self.results):
            return EXIT_REGRESSED
        # DG-17: a wrapped gate's own "advisory grew" survives the wrapping.
        if any(r.status == "regressed" for r in self.results):
            return EXIT_REGRESSED
        # DG-14: last, so a genuine RED always outranks a partial fit.
        if not self.declared and self.skipped:
            return EXIT_COULD_NOT_MEASURE
        return EXIT_PASS


# DG-10: where a governed project keeps its own interpreter, most-preferred
# first. Both layouts are probed on every platform: the harness may run on
# Windows against a checkout created on POSIX, and a wrong guess here is the
# defect this list exists to close.
VENV_LAYOUTS: tuple[tuple[str, ...], ...] = (
    (".venv", "Scripts", "python.exe"),
    (".venv", "bin", "python"),
    ("venv", "Scripts", "python.exe"),
    ("venv", "bin", "python"),
)


def project_interpreter(root: Path) -> Path | None:
    """DG-10: the governed project's own interpreter, or None.

    Never falls back to `sys.executable`. That is the interpreter the *harness*
    is installed in, and running a project's suite under it verifies the
    harness's dependency set while naming the project's repository.
    """
    for layout in VENV_LAYOUTS:
        candidate = root.joinpath(*layout)
        if candidate.is_file():
            return candidate
    return None


def expected_interpreter(root: Path) -> Path:
    """DG-11: the path a missing environment would occupy, for the diagnostic.

    Used as argv[0] when no interpreter exists, so DG-8's could-not-measure
    reports the absent path by name instead of the gate guessing.
    """
    layout = VENV_LAYOUTS[0] if os.name == "nt" else VENV_LAYOUTS[1]
    return root.joinpath(*layout)


def builtin_steps(root: Path) -> list[Step]:
    """DG-1: what a repository that has declared nothing still gets."""
    resolved = project_interpreter(root)
    py = str(resolved if resolved is not None else expected_interpreter(root))
    return [
        # `requires` must cover EVERY path the argv names. Requiring only
        # `src` let ruff run against absent `tests`/`scripts` and exit E902 --
        # a step that linted nothing reporting RED, which is septa-78 again.
        Step("lint (ruff)", (py, "-m", "ruff", "check", "src", "tests", "scripts"),
             requires=("src", "tests", "scripts")),
        Step("core memory caps", (py, "-m", "septacore.memory"), requires=("MEMORY.md",)),
        Step("repo map freshness", (py, "-m", "septacore.repomap", "--check"),
             requires=("llms.txt",)),
        # FG-11: `requires` is the whole not-applicable contract here. A small
        # governed project does not acquire this ceremony by being governed --
        # with no FIGURES.md the step does not run and cannot be RED.
        Step("published figures", (py, "-m", "septacore.figures", "--check"),
             requires=("FIGURES.md",)),
        Step("spec traceability", (py, "-m", "septacore.traceability"), requires=("specs",)),
        # SP-1: the certifier must install without a model client, so the edge
        # is a stage rather than an intention.
        Step("plane separation", (py, "-m", "septacore.planes"),
             requires=("src/septacore",)),
        Step("skill integrity", (py, "-m", "septacore.skills"), requires=(".pi/skills",)),
        Step("unit tests", (py, "-m", "pytest"), requires=("tests",)),
        # DL-3: advisory, and it must stay advisory. This is the only step that
        # reads flow rather than state, and a blocking verdict here would be
        # cleared only by the merge it was blocking.
        Step("delivery", (py, "-m", "septacore.delivery"), kind="advisory",
             requires=(".git",)),
    ]


def load_steps(root: Path) -> list[Step]:
    """DG-1/DG-2/DG-3: declared steps, or the built-in ones."""
    declaration = root / DECLARATION
    if not declaration.is_file():
        return builtin_steps(root)

    # DG-25: reading the declaration is itself fallible. DG-21 validates the
    # STEPS; nothing validated the document around them, so a bare array and a
    # file PowerShell wrote (Out-File is UTF-16LE by default) both escaped as
    # tracebacks -- one of them reported as RED, which says the code is wrong
    # when the truth is the gate could not read its own configuration.
    try:
        text = declaration.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DeclarationError(
            f"{DECLARATION} could not be decoded as UTF-8: {exc}. On Windows, "
            "PowerShell's Out-File and > write UTF-16LE by default"
        ) from exc
    except OSError as exc:
        raise DeclarationError(f"{DECLARATION} could not be read: {exc}") from exc
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DeclarationError(f"{DECLARATION} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise DeclarationError(
            f"{DECLARATION} must be a JSON object with a 'steps' key, not "
            f"{type(payload).__name__}"
        )

    raw_steps = payload.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise DeclarationError(f"{DECLARATION} declares no steps")

    steps: list[Step] = []
    for index, raw in enumerate(raw_steps):
        # DG-21: a declaration the gate half-understands is worse than one it
        # rejects. A rejected declaration is fixed in a minute; a
        # half-understood one produces a verdict.
        if not isinstance(raw, dict):
            raise DeclarationError(f"step {index} must be an object, not {type(raw).__name__}")
        unknown = sorted(
            key for key in raw
            if key not in KNOWN_STEP_KEYS and not key.startswith("_")
        )
        if unknown:
            raise DeclarationError(
                f"step {index}: unimplemented key(s) {unknown}. The gate does not "
                f"act on these, and silently ignoring one is how a step runs with "
                f"the wrong settings. Known keys: {sorted(KNOWN_STEP_KEYS)}; "
                f"prefix a key with _ to make it a comment"
            )
        name = raw.get("name")
        argv = raw.get("argv")
        if not isinstance(name, str) or not name:
            raise DeclarationError(f"step {index}: name must be a non-empty string")
        if not isinstance(argv, list) or not argv:
            raise DeclarationError(f"step {name!r}: argv must be a non-empty list")
        if not all(isinstance(part, str) for part in argv):
            # DG-3: a list of strings, never a shell string and never nested.
            raise DeclarationError(f"step {name!r}: argv must be a list of strings")
        cwd = raw.get("cwd", ".")
        if not isinstance(cwd, str):
            raise DeclarationError(f"step {name!r}: cwd must be a string")
        requires = raw.get("requires", ())
        if isinstance(requires, str) or not isinstance(requires, (list, tuple)):
            # A string here becomes one required path PER CHARACTER, so the
            # step is permanently NOT APPLICABLE while looking declared.
            raise DeclarationError(
                f"step {name!r}: requires must be a list of paths, not "
                f"{type(requires).__name__}"
            )
        if not all(isinstance(path, str) for path in requires):
            raise DeclarationError(f"step {name!r}: requires must be a list of strings")
        kind = raw.get("kind", "blocking")
        if kind not in KINDS:
            raise DeclarationError(f"step {name!r}: kind must be one of {sorted(KINDS)}")
        exit_map = raw.get("exit_map", {})
        if not isinstance(exit_map, dict) or not all(
            isinstance(k, str) and v in OUTCOMES for k, v in exit_map.items()
        ):
            # DG-17: an outcome the gate does not know is a declaration error,
            # not a silently ignored key.
            raise DeclarationError(
                f"step {name!r}: exit_map must map exit codes to "
                f"{sorted(OUTCOMES)}"
            )
        timeout = raw.get("timeout", DEFAULT_TIMEOUT)
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise DeclarationError(
                f"step {name!r}: timeout must be a positive number of seconds"
            )
        steps.append(Step(
            name=name,
            argv=tuple(argv),
            cwd=cwd,
            kind=kind,
            requires=tuple(requires),
            exit_map=exit_map,
            timeout=float(timeout),
        ))
    return steps


def census(root: Path) -> dict[str, int]:
    """DG-9: source languages present, so an ungoverned one is visible.

    Prunes ignored directories during the walk rather than filtering after.
    `rglob` descends into `.venv` and `node_modules` and then discards them,
    which measured 461ms to count 28 files here and would walk six figures of
    files on a repository with vendored dependencies -- on every gate run.
    """
    counts: dict[str, int] = {}
    for _, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for filename in filenames:
            language = CENSUS_LANGUAGES.get(Path(filename).suffix.lower())
            if language:
                counts[language] = counts.get(language, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))


def is_declared(root: Path) -> bool:
    """DG-14: whether these steps are the repository's claim or our guess."""
    return (root / DECLARATION).is_file()


def _names_a_path(name: str) -> bool:
    """DG-26: is this a path somebody wrote down, or a bare name for PATH?"""
    return "/" in name or "\\" in name or Path(name).is_absolute()


def resolve_step_executable(step: Step, root: Path) -> str | None:
    """DG-26/DG-27: the absolute program this step launches, or None.

    A **path** resolves against the step's own working directory and is
    returned absolute. Handing a relative executable to the operating system is
    the defect septa-159 records: Windows resolves a relative application name
    against the *parent* process's working directory and ignores ``cwd``, so the
    gate launched the harness's interpreter while reporting the project's.

    A **bare name** still goes through ``PATH`` -- DG-16 depends on it, because
    ``shutil.which`` honours PATHEXT and turns ``npm`` into ``npm.CMD``.

    Returning None means *could not measure*: DG-27 forbids falling back to a
    PATH lookup when a written-down path is absent, since a different file
    sharing the basename is not the file that was declared.
    """
    name = step.argv[0]
    if _names_a_path(name):
        candidate = (root / step.cwd / name)
        if not candidate.is_file():
            # DG-27: refuse. The tempting wrong implementation is to fall back
            # to `shutil.which(Path(name).name)`, which finds a DIFFERENT file
            # sharing the basename and launches it under the declared name.
            return None
        # DG-26: absolute, but NOT `Path.resolve()`. A venv interpreter is a
        # symlink to the base one on POSIX, and dereferencing it moves
        # `sys.prefix` outside the environment, so the venv's site-packages
        # vanish. That is septa-159 again, reached by trying to fix it: CI
        # resolved `.venv/bin/python` to the hosted toolchain's python3.13 and
        # `septacore` stopped being importable.
        return os.path.abspath(candidate)
    return shutil.which(name)


def run(
    root: Path,
    steps: list[Step] | None = None,
    on_step: Callable[[Step, list[str]], None] | None = None,
    declared: bool | None = None,
) -> GateReport:
    """Execute the applicable steps and report what actually happened.

    Whether a repository DECLARED its steps is a fact about the REPOSITORY,
    not about how the caller invoked this function. Treating an explicit
    *steps* list as the caller's own claim made `declared` always True from
    gate.main(), which passes one -- so DG-14 never fired in the shipped path
    and the false GREEN it was written to kill was live again (septa-126).
    Pass *declared* only to override the root's own answer.

    *on_step* is called with each step and its resolved argv just before
    launch, so a caller can print progress without owning the loop -- which is
    what made the census run once per step and cost 421ms of a 500ms budget on
    a 60-file project (septa-124).
    """
    run_started = time.perf_counter()
    report = GateReport(
        root=root,
        census=census(root),
        declared=is_declared(root) if declared is None else declared,
    )
    for step in steps if steps is not None else load_steps(root):
        if not step.applicable(root):
            report.results.append(StepResult(step, "not-applicable"))
            continue
        # DG-8: a missing toolchain is not a defect in the code under test.
        # DG-15: a declaration naming a directory the repository has since
        # moved must report, not raise. This is resolved FIRST now, because
        # DG-26 resolves the executable against it.
        workdir = root / step.cwd
        if not workdir.is_dir():
            report.results.append(StepResult(step, "could-not-measure"))
            continue
        # DG-16/DG-26: run the thing we checked for, and never a relative path.
        resolved = resolve_step_executable(step, root)
        if resolved is None:
            report.results.append(StepResult(step, "could-not-measure"))
            continue
        argv = [resolved, *step.argv[1:]]
        # GT-1: announce the resolved command immediately before launching it,
        # so a caller can print progress without owning the loop -- owning it
        # is what made the census run once per step (septa-124).
        if on_step is not None:
            on_step(step, argv)
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                argv, cwd=workdir, check=False,
                stdin=subprocess.DEVNULL,  # PS-14
                timeout=step.timeout,  # DG-20
            )
        except subprocess.TimeoutExpired:
            # DG-20: could-not-measure rather than failed. A killed step might
            # have hung or might have been legitimately slow, and the gate
            # cannot tell -- naming the budget is what lets the operator.
            report.results.append(StepResult(
                step, "could-not-measure", TIMED_OUT,
                duration=time.perf_counter() - started,
            ))
            continue
        except OSError:
            # DG-15: any launch the OS refuses is could-not-measure. The gate
            # must never crash on the repository it is verifying.
            report.results.append(StepResult(
                step, "could-not-measure", duration=time.perf_counter() - started
            ))
            continue
        status = step.outcome(completed.returncode)  # DG-17/DG-18
        # DG-12: classify AFTER the fact, so a green run pays nothing for it.
        if status == "failed" and not _module_is_importable(step, root):
            status = "could-not-measure"
        report.results.append(StepResult(
            step, status, completed.returncode,
            duration=time.perf_counter() - started,
        ))
    report.wall_seconds = time.perf_counter() - run_started
    return report


def _module_is_importable(step: Step, root: Path) -> bool:
    """DG-12: can the step's interpreter import the module it was asked to run?

    `python -m ruff` with no ruff installed exits non-zero exactly like a lint
    failure does. Only the import tells the two apart, and a missing tool is
    DG-8's could-not-measure rather than a defect in the code under test.
    """
    argv = step.argv
    if len(argv) < 3 or argv[1] != "-m":
        return True
    try:
        probe = subprocess.run(
            [resolve_step_executable(step, root) or argv[0], "-c", f"import {argv[2]}"],
            cwd=root / step.cwd, check=False,
            stdin=subprocess.DEVNULL, capture_output=True,
            timeout=PROBE_TIMEOUT,  # DG-20
        )
    except (OSError, subprocess.TimeoutExpired):
        # The step itself launched, so this probe failing tells us nothing.
        # Leave the failure classified as a failure rather than inventing one.
        return True
    return probe.returncode == 0


def header_lines(root: Path) -> list[str]:
    """PO-4/DG-13: what the gate says BEFORE it runs anything.

    Both facts answer "which repository is this verdict about" -- the root and
    the interpreter are the two halves of that question -- so both belong ahead
    of the first stage rather than in the footer, where they would be read
    after the results they qualify.
    """
    lines = [f"[check] repository: {root}"]
    interpreter = project_interpreter(root)
    if interpreter is not None:
        lines.append(f"[check] interpreter: {interpreter}")
    return lines


def summary_lines(report: GateReport) -> list[str]:
    """DG-6/DG-9/DG-19: the summary that makes a narrowed gate visible."""
    lines: list[str] = []
    interpreter = project_interpreter(report.root)

    for result in report.results:
        if result.status == "not-applicable":
            missing = ", ".join(
                r for r in result.step.requires
                if not (report.root / r).exists()
            )
            lines.append(f"[check] SKIP {result.step.name} - requires {missing}")
        elif result.status == "could-not-measure":
            # DG-20/DG-15: say WHICH kind of "could not tell" this was, or the
            # operator reads "not found" about a tool that was found and hung.
            if result.exit_code == TIMED_OUT:
                reason = f"timeout after {result.step.timeout:g}s"
            elif shutil.which(result.step.argv[0]) or Path(result.step.argv[0]).exists():
                reason = "could not run to completion"
            else:
                reason = f"{result.step.argv[0]} not found"
            lines.append(f"[check] COULD NOT MEASURE {result.step.name} - {reason}")
        elif result.status == "regressed":
            lines.append(
                f"[check] REGRESSED - {result.step.name} (exit {result.exit_code})"
            )
        elif result.status == "failed":
            lines.append(
                f"[check] {'RED' if result.step.kind == 'blocking' else 'REGRESSED'}"
                f" - {result.step.name} (exit {result.exit_code})"
            )

    # DG-23: the harness's own cost, separately from the work it ran.
    lines.append(
        f"[check] harness overhead {report.overhead_seconds * 1000:.0f}ms, "
        f"steps {report.step_seconds:.1f}s"
    )

    ran, skipped = len(report.ran), len(report.skipped)
    unmeasured = len(report.unmeasured)
    lines.append(
        f"[check] {ran} step(s) ran, {skipped} not applicable, "
        f"{unmeasured} could not measure"
    )

    # DG-11: an absent environment is not a licence to borrow the harness's, so
    # say what would fix it rather than leaving could-not-measure unexplained.
    if interpreter is None and any(
        r.status == "could-not-measure" and "-m" in r.step.argv
        for r in report.results
    ):
        lines.append(
            f"[check] no interpreter under the governed root - create "
            f"{expected_interpreter(report.root).parent.parent.name}, or declare "
            f"steps in {DECLARATION}"
        )

    if report.census:
        covered = " ".join(
            " ".join(r.step.argv) for r in report.ran if r.step.kind == "blocking"
        ).lower()
        # DG-9: name every language present; mark those no blocking step touched.
        parts = []
        for language, count in report.census.items():
            # Match the language name or a DOTTED extension. A bare extension
            # substring-matches unrelated words -- "ts" is inside "scripts",
            # which reported TypeScript as covered by a Python lint step.
            seen = language.lower() in covered or any(
                ext in covered
                for ext, name in CENSUS_LANGUAGES.items() if name == language
            )
            parts.append(f"{language}:{count}{'' if seen else ' (no blocking step)'}")
        lines.append(f"[check] languages present - {', '.join(parts)}")

    code = report.exit_code()
    partial = not report.declared and bool(report.skipped)
    if partial:
        # DG-14: name the remedy, and never let "verified nothing" describe a
        # run that verified part of the tree -- the two are different lies.
        lines.append(
            f"[check] built-in steps only, and {len(report.skipped)} did not "
            f"apply - run `septacore init`, or declare steps in {DECLARATION}"
        )
    verdict = {
        EXIT_PASS: "GREEN - all applicable steps passed",
        EXIT_FAILED: "RED - a blocking step failed",
        EXIT_COULD_NOT_MEASURE: (
            "NOT MEASURED - the built-in steps only partly fit this repository"
            if partial
            else "NOT MEASURED - the gate verified nothing"
        ),
        EXIT_REGRESSED: "REGRESSED - an advisory or ratchet step grew",
    }[code]
    lines.append(f"[check] {verdict}")
    return lines


def report_lines(report: GateReport) -> list[str]:
    """The whole report: what the gate said before, and what it said after."""
    return header_lines(report.root) + summary_lines(report)


def _dry_run(root: Path, steps: list[Step]) -> int:
    """DG-24: say what would run, and run none of it.

    First contact with a repository executed its real test suite with no
    opt-in. That suite may reach a database, spend credentials, or take twenty
    minutes -- and even when harmless, pytest writes .pytest_cache/ into a tree
    the harness claimed only to verify.
    """
    for step in steps:
        if not step.applicable(root):
            missing = ", ".join(
                r for r in step.requires if not (root / r).exists()
            )
            print(f"[check] SKIP {step.name} - requires {missing}")
            continue
        # The RESOLVED argv, not the declared one: `npm` and `npm.CMD` are
        # different answers to "what will run here" (DG-16).
        # DG-26: the dry run must print what would ACTUALLY launch, or it
        # certifies a command the real run does not make.
        resolved = resolve_step_executable(step, root) or step.argv[0]
        command = " ".join([resolved, *step.argv[1:]])
        print(f"[check] WOULD RUN {step.name}: {command}")
        print(f"[check]   in {root / step.cwd}")
    print(f"[check] --dry-run: {len(steps)} step(s) inspected, none executed")
    return EXIT_PASS


def main(argv: list[str] | None = None) -> int:
    """Gate entry point over the declared steps."""
    import argparse

    from septacore.repo import (
        UngovernedRepositoryError,
        require_governed,
        resolve_root,
    )

    parser = argparse.ArgumentParser(description="Run the declared gate.")
    parser.add_argument("--repo", default=None, help="repository to govern")
    parser.add_argument("--dry-run", action="store_true",
                        help="print what each step would run, execute nothing")
    args = parser.parse_args(argv)

    root = resolve_root(args.repo)
    try:
        require_governed(root)
    except UngovernedRepositoryError as exc:
        print(f"[check] NOT MEASURED - {exc}")
        return EXIT_COULD_NOT_MEASURE

    try:
        steps = load_steps(root)
    except DeclarationError as exc:
        print(f"[check] NOT MEASURED - {exc}")
        return EXIT_COULD_NOT_MEASURE

    for line in header_lines(root):
        print(line, flush=True)

    if args.dry_run:  # DG-24
        return _dry_run(root, steps)

    # DG-23: main drives its own loop, so it must time its own wall clock.
    # Leaving it at zero prints "overhead 0ms", which is a false measurement
    # rather than a missing one.
    # GT-1: echo the RESOLVED command before each step, so the gate is
    # auditable without reading its source and the operator sees what actually
    # launched -- `npm` and `npm.CMD` are different answers (DG-16).
    def announce(step: Step, argv: list[str]) -> None:
        print(f"[check] {step.name}: {' '.join(argv)}", flush=True)

    # One call, so the governed tree is walked once (septa-124).
    report = run(root, steps, on_step=announce)
    for line in summary_lines(report):
        print(line)
    return report.exit_code()


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
