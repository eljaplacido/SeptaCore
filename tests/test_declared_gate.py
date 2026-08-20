"""Executable form of SPEC-0012 (specs/0012-declared-gate.md).

Each test names the EARS requirement it encodes. Beads: septa-49, septa-67,
septa-78.

These exercise the gate against trees that are deliberately NOT shaped like
SeptaCore, because the defect this specification exists for -- a stage that
linted zero files and reported RED -- is only reachable from outside.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from septacore.gate import (
    EXIT_COULD_NOT_MEASURE,
    EXIT_FAILED,
    EXIT_PASS,
    EXIT_REGRESSED,
    DeclarationError,
    GateReport,
    Step,
    StepResult,
    builtin_steps,
    census,
    load_steps,
    report_lines,
    resolve_step_executable,
    run,
)


def declare(root: Path, steps: list[dict]) -> None:
    (root / ".septacore.json").write_text(
        json.dumps({"steps": steps}, indent=2), encoding="utf-8"
    )


OK = [sys.executable, "-c", "pass"]
FAIL = [sys.executable, "-c", "raise SystemExit(1)"]


class TestDeclaration:
    def test_dg1_a_repository_without_a_declaration_gets_the_builtins(
        self, tmp_path: Path
    ) -> None:
        assert load_steps(tmp_path) == builtin_steps(tmp_path)

    def test_dg1_a_declaration_replaces_the_builtins(self, tmp_path: Path) -> None:
        declare(tmp_path, [{"name": "wrap", "argv": ["npm", "run", "check"]}])
        steps = load_steps(tmp_path)
        assert [s.name for s in steps] == ["wrap"]
        assert steps[0].argv == ("npm", "run", "check")

    def test_dg2_a_step_needs_a_name_and_an_argv(self, tmp_path: Path) -> None:
        declare(tmp_path, [{"name": "no argv"}])
        with pytest.raises(DeclarationError, match="argv"):
            load_steps(tmp_path)

    def test_dg3_argv_must_be_a_list_never_a_shell_string(self, tmp_path: Path) -> None:
        """A shell string would be reinterpreted differently by PowerShell
        and POSIX; a list is identical on both."""
        declare(tmp_path, [{"name": "shellish", "argv": "npm run check"}])
        with pytest.raises(DeclarationError, match="argv"):
            load_steps(tmp_path)

    def test_dg2_kind_is_validated(self, tmp_path: Path) -> None:
        declare(tmp_path, [{"name": "x", "argv": ["a"], "kind": "mandatory"}])
        with pytest.raises(DeclarationError, match="kind"):
            load_steps(tmp_path)

    def test_dg2_malformed_json_is_not_measured_rather_than_ignored(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".septacore.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(DeclarationError, match="valid JSON"):
            load_steps(tmp_path)


class TestApplicability:
    def test_dg4_a_step_whose_requires_are_absent_does_not_run(
        self, tmp_path: Path
    ) -> None:
        """The defect this specification exists for: ruff was run against
        src/tests/scripts on a project that has none, linted zero files, and
        the gate reported RED."""
        step = Step("lint", tuple(FAIL), requires=("src",))
        report = run(tmp_path, [step])
        assert report.results[0].status == "not-applicable"
        assert report.ran == []

    def test_dg4_a_step_whose_requires_exist_does_run(self, tmp_path: Path) -> None:
        (tmp_path / "src").mkdir()
        report = run(tmp_path, [Step("lint", tuple(OK), requires=("src",))])
        assert report.results[0].status == "passed"

    def test_dg5_a_gate_where_nothing_applied_is_not_measured(
        self, tmp_path: Path
    ) -> None:
        """GT-6 at the gate level: a gate that ran nothing verified nothing."""
        report = run(tmp_path, [
            Step("a", tuple(OK), requires=("src",)),
            Step("b", tuple(OK), requires=("tests",)),
        ])
        assert report.ran == []
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg6_the_summary_names_what_was_skipped_and_why(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "src").mkdir()
        report = run(tmp_path, [
            Step("lint", tuple(OK), requires=("src",)),
            Step("types", tuple(OK), requires=("tsconfig.json",)),
        ])
        text = "\n".join(report_lines(report))
        assert "SKIP types" in text
        assert "tsconfig.json" in text
        assert "1 step(s) ran, 1 not applicable" in text


class TestExitContract:
    def test_dg7_all_blocking_steps_passing_is_zero(self, tmp_path: Path) -> None:
        assert run(tmp_path, [Step("a", tuple(OK))]).exit_code() == EXIT_PASS

    def test_dg7_a_failing_blocking_step_is_one(self, tmp_path: Path) -> None:
        assert run(tmp_path, [Step("a", tuple(FAIL))]).exit_code() == EXIT_FAILED

    def test_dg7_a_failing_advisory_step_is_three_not_one(
        self, tmp_path: Path
    ) -> None:
        """Two exit values cannot distinguish 'this code is wrong' from
        'an advisory grew'."""
        report = run(tmp_path, [Step("a", tuple(FAIL), kind="advisory")])
        assert report.exit_code() == EXIT_REGRESSED

    def test_dg8_a_missing_toolchain_is_could_not_measure_not_a_failure(
        self, tmp_path: Path
    ) -> None:
        """A missing linter is not a defect in the code under test."""
        report = run(tmp_path, [Step("lint", ("septacore-no-such-binary", "check"))])
        assert report.results[0].status == "could-not-measure"
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg8_could_not_measure_outranks_a_pass(self, tmp_path: Path) -> None:
        report = run(tmp_path, [
            Step("ok", tuple(OK)),
            Step("absent", ("septacore-no-such-binary",)),
        ])
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE


class TestCensus:
    def test_dg9_the_census_counts_source_languages_present(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "a.py").write_text("", encoding="utf-8")
        (tmp_path / "b.tsx").write_text("", encoding="utf-8")
        (tmp_path / "c.tf").write_text("", encoding="utf-8")
        counts = census(tmp_path)
        assert counts["Python"] == 1
        assert counts["TypeScript"] == 1
        assert counts["Terraform"] == 1

    def test_dg9_vendored_and_build_directories_are_excluded(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "node_modules" / "pkg").mkdir(parents=True)
        (tmp_path / "node_modules" / "pkg" / "x.js").write_text("", encoding="utf-8")
        (tmp_path / "real.js").write_text("", encoding="utf-8")
        assert census(tmp_path)["JavaScript"] == 1

    def test_dg9_a_language_with_no_blocking_step_is_named_in_the_output(
        self, tmp_path: Path
    ) -> None:
        """The risk the declaration creates: a repository could pass by
        declaring one trivially-true step. The census cannot prevent that -
        it makes it impossible to do silently."""
        (tmp_path / "a.py").write_text("", encoding="utf-8")
        (tmp_path / "b.tf").write_text("", encoding="utf-8")
        report = GateReport(root=tmp_path, census=census(tmp_path))
        report.results.append(
            StepResult(Step("py", (sys.executable, "-m", "pytest")), "passed", 0)
        )
        text = "\n".join(report_lines(report))
        assert "Terraform:1 (no blocking step)" in text

    def test_dg9_a_bare_extension_must_not_substring_match(
        self, tmp_path: Path
    ) -> None:
        """Found by running it: `ts` is inside `scripts`, so a Python lint
        step reported TypeScript as covered."""
        (tmp_path / "a.ts").write_text("", encoding="utf-8")
        report = GateReport(root=tmp_path, census=census(tmp_path))
        report.results.append(
            StepResult(Step("lint", ("ruff", "check", "src", "tests", "scripts")),
                       "passed", 0)
        )
        text = "\n".join(report_lines(report))
        assert "TypeScript:1 (no blocking step)" in text


class TestBuiltinHonesty:
    def test_dg4_every_path_a_builtin_step_names_is_in_its_requires(
        self, tmp_path: Path
    ) -> None:
        """septa-78 in its final form: `requires` covering only some of the
        paths in argv let a step run against absent ones and report RED for
        having measured nothing."""
        for step in builtin_steps(tmp_path):
            named = {
                part for part in step.argv[1:]
                if not part.startswith("-") and "." not in part.split("/")[-1]
                or part.endswith((".md", ".txt"))
            }
            # Only path-like arguments matter; module names contain a dot.
            paths = {p for p in named if "septacore." not in p}
            for path in paths - {"check", "ruff", "pytest"}:
                assert path in step.requires, (
                    f"{step.name}: argv names {path!r} but requires does not"
                )

    def test_dg9_the_census_prunes_rather_than_filters(self, tmp_path: Path) -> None:
        """rglob descends into vendored trees and discards them afterwards,
        which measured 461ms to count 28 files. Pruning must make a large
        ignored tree cost nothing."""
        heavy = tmp_path / "node_modules" / "pkg"
        heavy.mkdir(parents=True)
        for i in range(300):
            (heavy / f"m{i}.js").write_text("", encoding="utf-8")
        (tmp_path / "real.py").write_text("", encoding="utf-8")

        import time

        start = time.perf_counter()
        counts = census(tmp_path)
        elapsed = time.perf_counter() - start

        assert counts == {"Python": 1}
        assert elapsed < 0.25, f"census walked the pruned tree ({elapsed:.3f}s)"


class TestTheInterpreter:
    """SPEC-0012 DG-10..DG-13, bead septa-91.

    Found by pointing the harness at two of the operator's real projects.
    `builtin_steps()` bound the interpreter to `sys.executable` -- the
    environment the HARNESS is installed in -- so every Python step ran the
    wrong dependency set against a repository it named correctly.
    """

    @staticmethod
    def _venv(root: Path, name: str = ".venv") -> Path:
        """Create a plausible virtualenv layout and return its interpreter.

        The Windows layout is created on every platform deliberately: the
        resolver must know both layouts regardless of where it runs, so this
        test is identical on the 3.10 and 3.13 CI legs and on Windows.
        """
        interpreter = root / name / "Scripts" / "python.exe"
        interpreter.parent.mkdir(parents=True, exist_ok=True)
        interpreter.write_text("", encoding="utf-8")
        return interpreter

    def test_dg10_builtin_python_steps_use_the_governed_roots_interpreter(
        self, tmp_path: Path
    ) -> None:
        interpreter = self._venv(tmp_path)

        pythons = {
            step.argv[0] for step in builtin_steps(tmp_path) if "-m" in step.argv
        }

        assert pythons == {str(interpreter)}
        assert sys.executable not in pythons, (
            "the harness's own interpreter reached a foreign project's gate"
        )

    def test_dg10_a_posix_layout_is_resolved_too(self, tmp_path: Path) -> None:
        interpreter = tmp_path / ".venv" / "bin" / "python"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("", encoding="utf-8")

        assert {s.argv[0] for s in builtin_steps(tmp_path) if "-m" in s.argv} == {
            str(interpreter)
        }

    def test_dg10_dot_venv_wins_over_venv(self, tmp_path: Path) -> None:
        preferred = self._venv(tmp_path, ".venv")
        self._venv(tmp_path, "venv")

        assert {s.argv[0] for s in builtin_steps(tmp_path) if "-m" in s.argv} == {
            str(preferred)
        }

    def test_dg11_without_a_project_interpreter_python_steps_cannot_measure(
        self, tmp_path: Path
    ) -> None:
        """No environment in the governed root is not a licence to guess. It
        must report could-not-measure rather than borrow the harness's."""
        (tmp_path / "tests").mkdir()

        report = run(tmp_path, [s for s in builtin_steps(tmp_path) if "-m" in s.argv])

        statuses = {r.status for r in report.results}

        assert report.results, "no steps were produced at all"
        assert "could-not-measure" in statuses
        assert not statuses & {"passed", "failed"}, (
            f"a step ran without a project interpreter: {statuses}"
        )
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg11_the_remedies_are_named(self, tmp_path: Path) -> None:
        (tmp_path / "tests").mkdir()
        report = run(tmp_path, [s for s in builtin_steps(tmp_path) if "-m" in s.argv])

        text = "\n".join(report_lines(report))

        assert ".septacore.json" in text, "the declaration remedy is not named"
        assert "interpreter" in text.lower()

    def test_dg12_an_unimportable_module_cannot_measure_rather_than_fail(
        self, tmp_path: Path
    ) -> None:
        """`python -m ruff` with no ruff installed exits non-zero and is
        indistinguishable from a lint failure by exit code alone."""
        step = Step("lint", (sys.executable, "-m", "septacore_not_a_real_module"))

        report = run(tmp_path, [step])

        assert report.results[0].status == "could-not-measure"
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg12_a_real_module_failing_is_still_a_failure(
        self, tmp_path: Path
    ) -> None:
        """The classification must not swallow genuine red. `json` imports
        cleanly, so a non-zero exit from it is a real defect."""
        step = Step("real", (sys.executable, "-m", "json", "/does/not/exist.json"))

        report = run(tmp_path, [step])

        assert report.results[0].status == "failed"
        assert report.exit_code() == EXIT_FAILED

    def test_dg13_the_header_names_the_resolved_interpreter(
        self, tmp_path: Path
    ) -> None:
        interpreter = self._venv(tmp_path)
        report = run(tmp_path, [Step("noop", tuple(OK))])

        assert str(interpreter) in "\n".join(report_lines(report))


class TestAGuessThatPartlyFits:
    """SPEC-0012 DG-14, bead septa-100.

    Measured on a real project with eleven gates of its own: one built-in
    applied, five skipped, and the gate printed GREEN. Every line above the
    verdict was true and the verdict was false.
    """

    @staticmethod
    def _report(declared: bool, root: Path) -> GateReport:
        report = GateReport(root=root, declared=declared)
        report.results = [
            StepResult(Step("ran", ("x",), requires=("tests",)), "passed", 0),
            *[
                StepResult(Step(f"skip{i}", ("y",), requires=("absent",)), "not-applicable")
                for i in range(5)
            ],
        ]
        return report

    def test_dg14_a_root_without_a_declaration_is_marked_undeclared(
        self, tmp_path: Path
    ) -> None:
        assert run(tmp_path).declared is False

    def test_dg14_a_declared_root_is_marked_declared(self, tmp_path: Path) -> None:
        declare(tmp_path, [{"name": "noop", "argv": list(OK)}])
        assert run(tmp_path).declared is True

    def test_dg14_partially_applicable_builtins_are_not_green(
        self, tmp_path: Path
    ) -> None:
        assert self._report(declared=False, root=tmp_path).exit_code() == (
            EXIT_COULD_NOT_MEASURE
        )

    def test_dg14_a_declared_gate_may_skip_and_stay_green(self, tmp_path: Path) -> None:
        """A declared step that skips is the project's own design -- an
        optional frontend, a platform-specific step -- not a blind spot."""
        assert self._report(declared=True, root=tmp_path).exit_code() == EXIT_PASS

    def test_dg14_fully_applicable_builtins_stay_green(self, tmp_path: Path) -> None:
        """The rule keys on skipped built-ins, not on the absence of a
        declaration, so SeptaCore's own gate is unaffected."""
        report = GateReport(root=tmp_path, declared=False)
        report.results = [StepResult(Step("ran", ("x",)), "passed", 0)]

        assert report.exit_code() == EXIT_PASS

    def test_dg14_a_real_failure_still_outranks_a_partial_fit(
        self, tmp_path: Path
    ) -> None:
        """Partial coverage must not downgrade a genuine RED to unmeasured."""
        report = self._report(declared=False, root=tmp_path)
        report.results.append(StepResult(Step("bad", ("z",)), "failed", 1))

        assert report.exit_code() == EXIT_FAILED

    def test_dg14_the_remedy_is_named(self, tmp_path: Path) -> None:
        text = "\n".join(report_lines(self._report(declared=False, root=tmp_path)))

        assert "septacore init" in text
        assert "5" in text, "the count of inapplicable built-ins is not reported"


class TestLaunchFailures:
    """SPEC-0012 DG-15/DG-16, bead septa-105.

    `shutil.which("npm")` resolves `npm.CMD` through PATHEXT, so DG-8's guard
    passes and `subprocess.run(["npm", ...])` then raises. PS-11 taught this
    lesson for resolution; the gate had learned it for the guard and not for
    the launch.
    """

    def test_dg15_a_step_that_cannot_be_launched_cannot_measure(
        self, tmp_path: Path
    ) -> None:
        """A directory is resolvable as a path and unlaunchable as a program,
        which is the shim failure without needing npm installed."""
        (tmp_path / "notaprogram").mkdir()
        step = Step("shim", (str(tmp_path / "notaprogram"),))

        report = run(tmp_path, [step])

        assert report.results[0].status == "could-not-measure"
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg15_a_missing_cwd_cannot_measure_rather_than_raise(
        self, tmp_path: Path
    ) -> None:
        step = Step("moved", tuple(OK), cwd="src/frontend")

        report = run(tmp_path, [step])

        assert report.results[0].status == "could-not-measure"

    def test_dg15_one_unlaunchable_step_does_not_stop_the_others(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "notaprogram").mkdir()
        steps = [
            Step("shim", (str(tmp_path / "notaprogram"),)),
            Step("real", tuple(OK)),
        ]

        report = run(tmp_path, steps)

        assert [r.status for r in report.results] == ["could-not-measure", "passed"]

    @pytest.mark.skipif(os.name != "nt", reason="PATHEXT shims are a Windows shape")
    def test_dg16_a_step_is_executed_by_its_resolved_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The gate must run the thing it checked for.

        This is verified on Windows only, and deliberately so. The gap between
        *resolvable* and *launchable* is created by PATHEXT: `shutil.which`
        finds `shim.cmd` for the bare name `shim`, and `subprocess` with
        shell=False cannot launch it. On POSIX both agree, so the mutation is
        equivalent there and no test can kill it -- the same interpreter- and
        platform-conditional verification SPEC-0009 records for KN-2/KN-5.
        """
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        shim = bin_dir / "shim.cmd"
        shim.write_bytes(b"@echo off\r\nexit /b 0\r\n")
        monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

        report = run(tmp_path, [Step("shim", ("shim",))])

        assert report.results[0].status == "passed", (
            "a PATHEXT shim was resolved by which() and launched by bare name"
        )


class TestAWrappedGateKeepsItsMeaning:
    """SPEC-0012 DG-17/DG-18/DG-19, beads septa-111 and septa-115.

    climatenews/scripts/verify.sh exits 0/1/2/3 -- the contract DG-7 was
    adopted from -- and wrapping it flattened every non-zero to RED. The
    harness borrowed a four-value contract and destroyed it in the one
    operation the declared gate exists to perform.
    """

    @staticmethod
    def _exits(code: int) -> tuple[str, ...]:
        return (sys.executable, "-c", f"raise SystemExit({code})")

    VERIFY_SH = {"0": "passed", "1": "failed", "2": "could-not-measure", "3": "regressed"}

    def test_dg17_a_mapped_could_not_measure_is_not_red(self, tmp_path: Path) -> None:
        step = Step("verify", self._exits(2), exit_map=self.VERIFY_SH)

        report = run(tmp_path, [step])

        assert report.results[0].status == "could-not-measure"
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg17_a_mapped_ratchet_regression_is_not_red(self, tmp_path: Path) -> None:
        step = Step("verify", self._exits(3), exit_map=self.VERIFY_SH)

        report = run(tmp_path, [step])

        assert report.results[0].status == "regressed"
        assert report.exit_code() == EXIT_REGRESSED

    def test_dg17_a_mapped_failure_is_still_red(self, tmp_path: Path) -> None:
        report = run(tmp_path, [Step("verify", self._exits(1), exit_map=self.VERIFY_SH)])

        assert report.exit_code() == EXIT_FAILED

    def test_dg17_a_mapped_zero_still_passes(self, tmp_path: Path) -> None:
        report = run(tmp_path, [Step("verify", self._exits(0), exit_map=self.VERIFY_SH)])

        assert report.exit_code() == EXIT_PASS

    def test_dg17_the_map_is_read_from_the_declaration(self, tmp_path: Path) -> None:
        declare(tmp_path, [{
            "name": "verify",
            "argv": list(self._exits(2)),
            "exit_map": self.VERIFY_SH,
        }])

        steps = load_steps(tmp_path)

        assert steps[0].exit_map == self.VERIFY_SH

    def test_dg18_an_unmapped_code_is_still_a_failure(self, tmp_path: Path) -> None:
        """The gate must not infer a meaning it was not told: most tools have
        no contract beyond zero-or-not."""
        report = run(tmp_path, [Step("plain", self._exits(2))])

        assert report.results[0].status == "failed"
        assert report.exit_code() == EXIT_FAILED

    def test_dg18_a_code_outside_the_map_falls_back(self, tmp_path: Path) -> None:
        step = Step("verify", self._exits(7), exit_map=self.VERIFY_SH)

        report = run(tmp_path, [step])

        assert report.results[0].status == "failed"

    def test_dg19_the_summary_accounts_for_every_attempted_step(
        self, tmp_path: Path
    ) -> None:
        """Measured: two unmeasurable steps printed '0 step(s) ran, 0 not
        applicable'. Two steps vanished between declaration and summary."""
        steps = [
            Step("ok", tuple(OK)),
            Step("gone", ("definitely-not-a-real-executable-xyz",)),
            Step("skipped", tuple(OK), requires=("absent",)),
        ]

        report = run(tmp_path, steps)
        summary = next(line for line in report_lines(report) if "step(s) ran" in line)

        assert "1 step(s) ran" in summary
        assert "1 not applicable" in summary
        assert "1 could not measure" in summary

    def test_dg19_the_three_buckets_sum_to_the_steps_attempted(
        self, tmp_path: Path
    ) -> None:
        steps = [
            Step("ok", tuple(OK)),
            Step("gone", ("definitely-not-a-real-executable-xyz",)),
            Step("skipped", tuple(OK), requires=("absent",)),
            Step("bad", tuple(FAIL)),
        ]

        report = run(tmp_path, steps)

        assert len(report.ran) + len(report.skipped) + len(report.unmeasured) == len(
            steps
        )


class TestTheHeaderComesFirst:
    """SPEC-0012 DG-13, bead septa-95.

    DG-13 says the interpreter is named "alongside the governed root" so a run
    against the wrong environment is visible in the header. It was printed in
    the footer, after the results it qualifies.
    """

    def test_dg13_the_interpreter_is_named_before_the_first_step_runs(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.gate import main as gate_main

        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        interpreter = tmp_path / ".venv" / "Scripts" / "python.exe"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("", encoding="utf-8")
        declare(tmp_path, [{"name": "step-one", "argv": list(OK)}])

        gate_main(["--repo", str(tmp_path)])
        lines = capsys.readouterr().out.splitlines()

        header = next(i for i, line in enumerate(lines) if "interpreter:" in line)
        first_step = next(i for i, line in enumerate(lines) if "step-one" in line)
        assert header < first_step, "the interpreter was reported after the run"


class TestNoStepRunsUnbounded:
    """SPEC-0012 DG-20, bead septa-112.

    subprocess.run carried no timeout at any layer, so a hung suite hung the
    gate forever with no verdict. PS-14 is the precedent: nine minutes, zero
    bytes on both streams.
    """

    SLEEP = "import time; time.sleep(30)"

    def test_dg20_a_step_that_exceeds_its_budget_cannot_measure(
        self, tmp_path: Path
    ) -> None:
        step = Step("hangs", (sys.executable, "-c", self.SLEEP), timeout=1.0)

        report = run(tmp_path, [step])

        assert report.results[0].status == "could-not-measure"
        assert report.exit_code() == EXIT_COULD_NOT_MEASURE

    def test_dg20_the_budget_is_named_in_the_report(self, tmp_path: Path) -> None:
        step = Step("hangs", (sys.executable, "-c", self.SLEEP), timeout=1.0)

        report = run(tmp_path, [step])
        text = "\n".join(report_lines(report))

        assert "hangs" in text
        assert "1" in text and "timeout" in text.lower()

    def test_dg20_the_budget_is_read_from_the_declaration(
        self, tmp_path: Path
    ) -> None:
        declare(tmp_path, [{"name": "slow", "argv": list(OK), "timeout": 12.5}])

        assert load_steps(tmp_path)[0].timeout == 12.5

    def test_dg20_a_step_within_its_budget_is_unaffected(
        self, tmp_path: Path
    ) -> None:
        report = run(tmp_path, [Step("quick", tuple(OK), timeout=60.0)])

        assert report.results[0].status == "passed"

    def test_dg20_an_undeclared_step_still_has_a_finite_budget(self) -> None:
        """A default of None is how the hang survives a requirement written
        against it."""
        from septacore.gate import DEFAULT_TIMEOUT

        assert DEFAULT_TIMEOUT is not None and DEFAULT_TIMEOUT > 0
        assert Step("plain", tuple(OK)).timeout == DEFAULT_TIMEOUT


class TestADeclarationIsValidated:
    """SPEC-0012 DG-21/DG-22, beads septa-101, 102, 104, 107.

    A declaration the gate half-understands is worse than one it rejects. A
    rejected declaration is fixed in a minute; a half-understood one produces
    a verdict.
    """

    @staticmethod
    def _raises(root: Path, step: object) -> str:
        (root / ".septacore.json").write_text(
            json.dumps({"steps": [step]}), encoding="utf-8"
        )
        with pytest.raises(DeclarationError) as raised:
            load_steps(root)
        return str(raised.value)

    def test_dg21_requires_as_a_string_is_refused(self, tmp_path: Path) -> None:
        """It became ('t','e','s','t','s') -- five paths that never exist -- so
        the step was permanently NOT APPLICABLE while looking declared."""
        message = self._raises(
            tmp_path, {"name": "tests", "argv": ["x"], "requires": "tests"}
        )

        assert "requires" in message

    def test_dg21_a_step_that_is_not_an_object_is_refused(
        self, tmp_path: Path
    ) -> None:
        assert self._raises(tmp_path, ["not", "a", "step"])

    def test_dg21_a_null_argv_is_refused(self, tmp_path: Path) -> None:
        assert self._raises(tmp_path, {"name": "x", "argv": None})

    def test_dg21_a_nested_list_in_argv_is_refused(self, tmp_path: Path) -> None:
        assert self._raises(tmp_path, {"name": "x", "argv": ["a", ["b"]]})

    def test_dg21_a_cwd_that_is_not_a_string_is_refused(self, tmp_path: Path) -> None:
        assert self._raises(tmp_path, {"name": "x", "argv": ["a"], "cwd": 7})

    def test_dg21_an_unimplemented_key_is_refused(self, tmp_path: Path) -> None:
        """`env` is the first key an adopter reaches for. It was accepted and
        silently discarded, so the step ran with the wrong environment and the
        gate called the result authoritative."""
        message = self._raises(
            tmp_path, {"name": "x", "argv": ["a"], "env": {"KEY": "value"}}
        )

        assert "env" in message

    def test_dg21_a_comment_key_is_allowed(self, tmp_path: Path) -> None:
        """The declarations already in the field carry `_comment` keys, and
        JSON has no comment syntax. Refusing them would punish documentation."""
        declare(tmp_path, [{
            "name": "x", "argv": list(OK),
            "_comment": "why this step exists",
            "_note": "and another",
        }])

        assert [s.name for s in load_steps(tmp_path)] == ["x"]

    def test_dg22_a_blocking_failure_outranks_could_not_measure(
        self, tmp_path: Path
    ) -> None:
        """A single missing tool used to mask a genuine RED and report it as
        'nothing was checked'."""
        report = run(tmp_path, [
            Step("real-failure", tuple(FAIL)),
            Step("missing-tool", ("definitely-not-a-real-executable-xyz",)),
        ])

        assert report.exit_code() == EXIT_FAILED

    def test_dg22_could_not_measure_still_wins_when_nothing_failed(
        self, tmp_path: Path
    ) -> None:
        report = run(tmp_path, [
            Step("fine", tuple(OK)),
            Step("missing-tool", ("definitely-not-a-real-executable-xyz",)),
        ])

        assert report.exit_code() == EXIT_COULD_NOT_MEASURE


class TestTheGateMeasuresItself:
    """SPEC-0012 DG-23, bead septa-113.

    ADR-0008 pre-registered a 500 ms ceiling and ADR-0009 made it a plateau
    criterion, but StepResult carried no duration -- so the quantity had no
    representation anywhere in the code. A number nobody computes is a claim.
    """

    def test_dg23_each_step_records_how_long_it_took(self, tmp_path: Path) -> None:
        report = run(tmp_path, [Step("quick", tuple(OK))])

        assert report.results[0].duration >= 0.0
        assert report.results[0].duration < 30.0

    def test_dg23_the_report_separates_harness_overhead_from_step_time(
        self, tmp_path: Path
    ) -> None:
        slow = (sys.executable, "-c", "import time; time.sleep(0.3)")
        report = run(tmp_path, [Step("slow", slow)])

        assert report.step_seconds >= 0.25, "the step's own time was not counted"
        assert report.overhead_seconds < report.wall_seconds

    def test_dg23_overhead_stays_under_the_budget_on_a_large_repository(
        self, tmp_path: Path
    ) -> None:
        """The pre-registered threshold, now failable. The census is the one
        part of overhead that legitimately grows with the tree, so the rule is
        that overhead must not grow FASTER than the census does."""
        for i in range(60):
            package = tmp_path / f"pkg{i}"
            package.mkdir()
            for j in range(30):
                (package / f"m{j}.py").write_text("x = 1\n", encoding="utf-8")

        report = run(tmp_path, [Step(f"s{i}", tuple(OK)) for i in range(3)])

        assert report.overhead_seconds < 0.5, (
            f"harness overhead was {report.overhead_seconds:.3f}s over "
            f"{sum(report.census.values())} files"
        )

    def test_dg23_the_overhead_is_printed(self, tmp_path: Path) -> None:
        report = run(tmp_path, [Step("quick", tuple(OK))])

        text = "\n".join(report_lines(report))

        assert "overhead" in text.lower()


class TestTheGateCanBeAskedWhatItWouldDo:
    """SPEC-0012 DG-24, bead septa-114.

    First contact with a repository ran its real test suite, with no opt-in
    and no way to look first.
    """

    def test_dg24_a_dry_run_executes_nothing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.gate import main as gate_main

        (tmp_path / ".septacore.json").write_text(
            json.dumps({"steps": [{
                "name": "would-write",
                "argv": [sys.executable, "-c",
                         "open('SIDE_EFFECT', 'w').write('ran')"],
            }]}),
            encoding="utf-8",
        )

        assert gate_main(["--repo", str(tmp_path), "--dry-run"]) == EXIT_PASS

        assert not (tmp_path / "SIDE_EFFECT").exists(), "the gate ran the step"
        assert "would-write" in capsys.readouterr().out

    def test_dg24_the_resolved_argv_is_printed_not_the_declared_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """`npm` and `npm.CMD` are different answers to 'what will run here'."""
        from septacore.gate import main as gate_main

        (tmp_path / ".septacore.json").write_text(
            json.dumps({"steps": [{
                "name": "bare", "argv": [Path(sys.executable).name, "-c", "pass"],
            }]}),
            encoding="utf-8",
        )

        gate_main(["--repo", str(tmp_path), "--dry-run"])
        line = next(
            line for line in capsys.readouterr().out.splitlines()
            if "WOULD RUN bare" in line
        )
        printed = line.split(": ", 1)[1].split(" ", 1)[0]

        # NOT compared against sys.executable: PATH may resolve a DIFFERENT
        # interpreter than the one running the suite, which is the case on CI
        # and is why the first form of this test passed locally by
        # coincidence. What DG-16 requires is that the bare name was resolved
        # at all.
        assert Path(printed).is_absolute(), f"argv[0] was not resolved: {printed}"
        assert printed != Path(sys.executable).name

    def test_dg24_the_interpreter_and_cwd_are_named(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.gate import main as gate_main

        interpreter = tmp_path / ".venv" / "Scripts" / "python.exe"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("", encoding="utf-8")
        (tmp_path / "sub").mkdir()
        (tmp_path / ".septacore.json").write_text(
            json.dumps({"steps": [{
                "name": "elsewhere", "argv": list(OK), "cwd": "sub",
            }]}),
            encoding="utf-8",
        )

        gate_main(["--repo", str(tmp_path), "--dry-run"])
        output = capsys.readouterr().out

        assert str(interpreter) in output
        assert "sub" in output

    def test_dg23_the_entry_point_measures_its_own_wall_clock(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """main() drives its own loop, so a report built there starts with a
        zero wall clock -- and printed `overhead 0ms`, which is a false
        measurement rather than a missing one."""
        from septacore.gate import main as gate_main

        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        (tmp_path / ".septacore.json").write_text(
            json.dumps({"steps": [{
                "name": "slow",
                "argv": [sys.executable, "-c", "import time; time.sleep(0.2)"],
            }]}),
            encoding="utf-8",
        )

        gate_main(["--repo", str(tmp_path)])
        line = next(
            line for line in capsys.readouterr().out.splitlines()
            if "overhead" in line
        )

        import re

        overhead_ms = float(re.search(r"overhead (\d+)ms", line).group(1))
        step_seconds = float(re.search(r"steps ([\d.]+)s", line).group(1))

        assert step_seconds >= 0.2, f"the step's own time is missing: {line}"
        assert overhead_ms < 500, f"harness overhead exceeded the budget: {line}"


class TestTheGuardsActuallyGuard:
    """The three mutants that survived the first catalog run (SPEC-0008).

    Each of these rules was already "bound to a test", and each mutant proved
    the binding was on the outcome rather than on the rule. DG-8's `which`
    guard and DG-15's cwd check are both subsumed by the OSError catch -- delete
    either and the STATUS is identical, because the launch fails and is caught.
    What they actually buy is that no launch is attempted at all, and nothing
    asserted that.
    """

    def test_dg8_a_missing_executable_is_never_launched(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import subprocess as sub

        from septacore import gate as gate_module

        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError(f"the gate tried to launch {args!r}")

        monkeypatch.setattr(gate_module.subprocess, "run", forbidden)

        report = run(tmp_path, [Step("gone", ("definitely-not-a-real-exe-xyz",))])

        assert report.results[0].status == "could-not-measure"
        assert sub is not None  # the import is the point of the monkeypatch

    def test_dg15_a_missing_cwd_is_never_launched(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from septacore import gate as gate_module

        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError(f"the gate tried to launch {args!r}")

        monkeypatch.setattr(gate_module.subprocess, "run", forbidden)

        report = run(tmp_path, [Step("moved", tuple(OK), cwd="gone")])

        assert report.results[0].status == "could-not-measure"

    def test_dg23_the_overhead_is_measured_rather_than_reported_as_zero(
        self, tmp_path: Path
    ) -> None:
        """Every earlier DG-23 assertion was satisfied by "always return 0.0":
        `overhead < wall`, `overhead < 0.5` and `overhead_ms < 500` are all
        true of zero. Walking a real tree costs real time, so the measurement
        must be strictly positive."""
        for i in range(40):
            package = tmp_path / f"pkg{i}"
            package.mkdir()
            for j in range(25):
                (package / f"m{j}.py").write_text("x = 1\n", encoding="utf-8")

        report = run(tmp_path, [Step("quick", tuple(OK))])

        assert report.overhead_seconds > 0.0, "overhead was reported as zero"
        assert report.overhead_seconds < 0.5


class TestTheTreeIsWalkedOnce:
    """DG-23 in its efficiency form, bead septa-124.

    Measured on a real adoption run: 421ms of harness overhead against a 500ms
    budget, on a 60-file project. main() computed the census and then called
    run() per step, which computed it again -- twelve walks of the same tree
    for eleven steps.
    """

    def test_dg23_the_census_is_computed_once_per_gate_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from septacore import gate as gate_module
        from septacore.gate import main as gate_main

        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        declare(tmp_path, [
            {"name": f"s{i}", "argv": list(OK)} for i in range(4)
        ])

        calls = 0
        real = gate_module.census

        def counted(root: Path) -> dict[str, int]:
            nonlocal calls
            calls += 1
            return real(root)

        monkeypatch.setattr(gate_module, "census", counted)
        gate_main(["--repo", str(tmp_path)])

        assert calls == 1, f"the governed tree was walked {calls} times"


class TestDG14ThroughTheRealEntryPoint:
    """septa-126. Every other DG-14 test builds a GateReport by hand with
    declared=False, so the requirement was traced, mutation-covered, and untrue
    of the product: gate.main() passes steps explicitly to run(), which treated
    an explicit list as the caller's own claim and set declared=True.

    A unit test that constructs the state it is testing cannot notice that
    nothing produces that state.
    """

    def test_dg14_a_partly_applicable_builtin_run_is_not_green_end_to_end(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Through gate.main(), the way an operator reaches it.

        The built-in list is stubbed rather than used verbatim so that one step
        genuinely PASSES and one is genuinely skipped -- which is the shape that
        produced `1 step(s) ran, 5 not applicable / GREEN` on a real project.
        Using the real built-ins here would report could-not-measure instead,
        and the test would pass without binding anything.
        """
        from septacore import gate as gate_module
        from septacore.gate import main as gate_main

        (tmp_path / ".beads").mkdir()

        monkeypatch.setattr(gate_module, "builtin_steps", lambda root: [
            Step("applies", tuple(OK)),
            Step("does not apply", tuple(OK), requires=("absent",)),
        ])

        code = gate_main(["--repo", str(tmp_path)])
        output = capsys.readouterr().out

        assert "GREEN" not in output, (
            "the built-in gate reported GREEN having skipped part of itself"
        )
        assert code == EXIT_COULD_NOT_MEASURE

    def test_dg14_run_reads_the_root_rather_than_the_call_shape(
        self, tmp_path: Path
    ) -> None:
        """The defect in one line: whether a repository DECLARED its steps is a
        fact about the repository, not about how the caller invoked run()."""
        from septacore.gate import load_steps, run

        assert run(tmp_path, load_steps(tmp_path)).declared is False

        declare(tmp_path, [{"name": "x", "argv": list(OK)}])
        assert run(tmp_path, load_steps(tmp_path)).declared is True


class TestReadingTheDeclarationIsFallible:
    """SPEC-0012 DG-25, bead septa-127."""

    def test_dg25_a_top_level_array_is_a_declaration_error(
        self, tmp_path: Path
    ) -> None:
        """`payload.get("steps")` on a list raised AttributeError, and the exit
        code said a blocking step failed."""
        (tmp_path / ".septacore.json").write_text(
            '[{"name": "a", "argv": ["x"]}]', encoding="utf-8"
        )

        with pytest.raises(DeclarationError):
            load_steps(tmp_path)

    @pytest.mark.parametrize("payload", ["null", "42", '"hello"', "[]"])
    def test_dg25_any_non_object_top_level_is_refused(
        self, tmp_path: Path, payload: str
    ) -> None:
        (tmp_path / ".septacore.json").write_text(payload, encoding="utf-8")

        with pytest.raises(DeclarationError):
            load_steps(tmp_path)

    def test_dg25_an_undecodable_declaration_is_refused(self, tmp_path: Path) -> None:
        """PowerShell's Out-File and > default to UTF-16LE on Windows, so this
        is what an operator gets from `'{...}' | Out-File .septacore.json`."""
        # encode("utf-16") includes the BOM, which is what PowerShell writes.
        # Without it the bytes happen to be valid UTF-8 (interleaved nulls) and
        # fail as invalid JSON instead -- still a DeclarationError, but a
        # different and much less helpful message.
        (tmp_path / ".septacore.json").write_bytes('{"steps": []}'.encode("utf-16"))

        with pytest.raises(DeclarationError, match="decode"):
            load_steps(tmp_path)

    def test_dg25_the_gate_reports_it_rather_than_crashing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.gate import main as gate_main

        (tmp_path / ".beads").mkdir()
        (tmp_path / ".septacore.json").write_bytes('{"steps": []}'.encode("utf-16"))

        assert gate_main(["--repo", str(tmp_path)]) == EXIT_COULD_NOT_MEASURE
        assert "NOT MEASURED" in capsys.readouterr().out


class TestRelativeExecutableResolution:
    """DG-26/DG-27: a path in argv[0] resolves against the STEP's directory.

    Provenance: septa-159, found by adopting `agentlab`. The gate printed the
    governed project's interpreter and launched the harness's, because Windows
    resolves a relative application name against the parent process's working
    directory and ignores `cwd`.

    Every assertion here is on the RESOLUTION, never on which binary ran. On
    POSIX the child chdirs before exec, so a which-binary assertion passes on a
    Linux runner against the unfixed code -- a test that cannot fail, which is
    exactly what TR-10 refuses.
    """

    @staticmethod
    def _declare(root: Path, argv: list[str], cwd: str = ".") -> list[Step]:
        (root / ".septacore.json").write_text(
            json.dumps({"steps": [{"name": "probe", "argv": argv, "cwd": cwd}]}),
            encoding="utf-8",
        )
        return load_steps(root)

    def test_dg26_a_relative_argv0_is_announced_as_an_absolute_path(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "governed"
        (root / "tools").mkdir(parents=True)
        probe = root / "tools" / "probe.exe"
        probe.write_bytes(b"")
        steps = self._declare(root, ["tools/probe.exe"])

        announced: list[list[str]] = []
        run(root, steps, on_step=lambda _s, argv: announced.append(argv))

        assert announced, "the step must have been reached at all"
        launched = Path(announced[0][0])
        assert launched.is_absolute(), f"a relative argv[0] was launched: {launched}"
        assert launched == probe.resolve(), "resolved against the wrong root"

    def test_dg26_resolution_is_against_the_step_cwd_not_the_root(
        self, tmp_path: Path
    ) -> None:
        """A step with its own `cwd` resolves relative to that subdirectory."""
        root = tmp_path / "governed"
        sub = root / "backend" / "bin"
        sub.mkdir(parents=True)
        probe = sub / "probe.exe"
        probe.write_bytes(b"")
        steps = self._declare(root, ["bin/probe.exe"], cwd="backend")

        announced: list[list[str]] = []
        run(root, steps, on_step=lambda _s, argv: announced.append(argv))
        assert announced
        assert Path(announced[0][0]) == probe.resolve()

    def test_dg26_a_bare_name_still_goes_through_path(self, tmp_path: Path) -> None:
        """DG-16 must survive: `npm` has no separator and belongs to PATH."""
        root = tmp_path / "governed"
        root.mkdir()
        interpreter = Path(sys.executable).name
        steps = self._declare(root, [interpreter, "-c", "pass"])

        announced: list[list[str]] = []
        run(root, steps, on_step=lambda _s, argv: announced.append(argv))
        assert announced, "a bare name resolvable on PATH must still run"
        assert Path(announced[0][0]).is_absolute(), "which() returns an absolute path"

    def test_dg27_a_path_that_does_not_exist_is_could_not_measure(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "governed"
        root.mkdir()
        steps = self._declare(root, [".venv/Scripts/python.exe", "-m", "pytest"])
        report = run(root, steps)
        assert [r.status for r in report.results] == ["could-not-measure"]

    def test_dg27_a_missing_path_does_not_fall_back_to_path_lookup(
        self, tmp_path: Path
    ) -> None:
        """The defect in one line: a written-down path must never become a
        different file that happens to share its basename."""
        root = tmp_path / "governed"
        root.mkdir()
        interpreter = Path(sys.executable).name
        # This basename IS resolvable on PATH; the declared path is not present.
        steps = self._declare(root, [f"nonexistent/{interpreter}", "-c", "pass"])
        report = run(root, steps)
        assert [r.status for r in report.results] == ["could-not-measure"], (
            "a path that does not exist must not silently resolve through PATH"
        )

    def test_dg26_resolution_does_not_dereference_symlinks(
        self, tmp_path: Path
    ) -> None:
        """A venv interpreter IS a symlink to the system one on POSIX.

        Dereferencing it hands back the base interpreter, whose `sys.prefix`
        is outside the virtual environment, so the venv's site-packages
        disappear -- the same class of defect as septa-159 and reached by
        trying to fix it. CI caught this: `.venv/bin/python` resolved to
        `/opt/hostedtoolcache/.../python3.13` and `septacore` was not importable.
        """
        root = tmp_path / "governed"
        real = root / "real"
        real.mkdir(parents=True)
        (real / "python.exe").write_bytes(b"")
        (root / ".venv").symlink_to(real, target_is_directory=True)

        steps = self._declare(root, [".venv/python.exe"])
        resolved = Path(resolve_step_executable(steps[0], root))

        assert resolved.is_absolute()
        assert resolved == Path(os.path.abspath(root / ".venv" / "python.exe")), (
            "the declared path must survive resolution, symlinks included"
        )
        assert ".venv" in resolved.parts, "the symlink was dereferenced"
