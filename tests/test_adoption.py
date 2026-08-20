"""Executable form of SPEC-0013 (specs/0013-adoption.md).

Each test names the EARS requirement it encodes. Bead: septa-94.

The module under test is `septacore.adopt`, not `init`: a module named
`init.py` beside `__init__.py` makes every grep, traceback and import line in
the package ambiguous. The operator-facing command stays `septacore init`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from septacore.adopt import (
    EXIT_BLOCKED,
    EXIT_CANNOT_ADOPT,
    EXIT_OK,
    Plan,
    main,
    plan_adoption,
    render,
)


@pytest.fixture
def python_project(tmp_path: Path) -> Path:
    """The smallest thing that is recognisably a Python project."""
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'x'\n\n[tool.ruff]\nline-length = 100\n", encoding="utf-8"
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    interpreter = tmp_path / ".venv" / "Scripts" / "python.exe"
    interpreter.parent.mkdir(parents=True)
    interpreter.write_text("", encoding="utf-8")
    return tmp_path


class TestWhatItActsOn:
    def test_in1_the_root_is_printed_before_anything_is_read(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main(["--repo", str(python_project), "--dry-run"])

        assert str(python_project) in capsys.readouterr().out

    def test_in2_an_ungoverned_root_is_adopted_rather_than_refused(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """PO-13 makes .septacore.json the proof of installation, and this is
        the command that writes it. A command gated on its own output can
        never run."""
        assert not (python_project / ".septacore.json").exists()

        assert main(["--repo", str(python_project)]) == EXIT_OK
        assert (python_project / ".septacore.json").is_file()
        assert "NOT MEASURED" not in capsys.readouterr().out


class TestItReadsAndDoesNotRun:
    def test_in3_detection_executes_nothing(
        self, python_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Adoption is first contact. A command that runs a stranger's suite to
        find out what it is has already done the thing nobody agreed to."""
        import subprocess

        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError(f"init executed a command: {args!r}")

        monkeypatch.setattr(subprocess, "run", forbidden)
        monkeypatch.setattr(subprocess, "Popen", forbidden)

        plan_adoption(python_project)

    def test_in4_at_most_one_file_is_written(self, python_project: Path) -> None:
        before = {p for p in python_project.rglob("*")}

        main(["--repo", str(python_project)])

        written = {p for p in python_project.rglob("*")} - before
        assert written == {python_project / ".septacore.json"}

    def test_in4_the_ledger_is_created_only_on_request(
        self, python_project: Path
    ) -> None:
        main(["--repo", str(python_project), "--with-ledger"])

        ledger = python_project / ".beads" / "issues.jsonl"
        assert ledger.is_file()
        assert ledger.read_text(encoding="utf-8") == ""

    def test_in5_an_existing_agents_file_is_never_touched(
        self, python_project: Path
    ) -> None:
        """Both target repositories carry an AGENTS.md written for other
        harnesses, with rules their authors rely on."""
        agents = python_project / "AGENTS.md"
        original = "# Somebody else's contract\n\nDo not lose this.\n"
        agents.write_text(original, encoding="utf-8")

        main(["--repo", str(python_project)])

        assert agents.read_text(encoding="utf-8") == original


class TestTheDeclaration:
    def test_in6_a_wrapper_script_wins_over_everything_else(
        self, python_project: Path
    ) -> None:
        scripts = python_project / "scripts"
        scripts.mkdir()
        (scripts / "verify.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")

        plan = plan_adoption(python_project)

        assert [s.step.name for s in plan.steps] == ["verify"]
        assert plan.steps[0].step.argv[-1] == "scripts/verify.sh"

    def test_in6_a_configured_tool_is_the_fallback(self, python_project: Path) -> None:
        plan = plan_adoption(python_project)

        names = [s.step.name for s in plan.steps]
        assert "lint" in names and "tests" in names

    def test_in7_every_step_names_the_file_it_came_from(
        self, python_project: Path
    ) -> None:
        """A plausible command is worse than no command, because it will be
        run. Each one must be traceable to something committed."""
        plan = plan_adoption(python_project)

        for emitted in plan.steps:
            assert emitted.source, f"{emitted.step.name} cites no source"
            assert (python_project / emitted.source).exists()

    def test_in8_the_bytes_are_a_pure_function_of_the_tree(
        self, python_project: Path
    ) -> None:
        first = render(plan_adoption(python_project))
        second = render(plan_adoption(python_project))

        assert first == second
        assert str(python_project) not in first, "an absolute path leaked in"

    def test_in8_the_declaration_is_loadable_by_the_gate(
        self, python_project: Path
    ) -> None:
        from septacore.gate import load_steps

        main(["--repo", str(python_project)])

        steps = load_steps(python_project)
        assert steps and all(s.argv for s in steps)


class TestTheHonestyRules:
    def test_in9_a_declaration_that_would_apply_to_nothing_is_refused(
        self, tmp_path: Path
    ) -> None:
        """A declaration REPLACES the built-ins, so a vacuous one converts
        DG-14's honest NOT MEASURED into a green line."""
        (tmp_path / "README.md").write_text("# just prose\n", encoding="utf-8")

        assert main(["--repo", str(tmp_path)]) == EXIT_CANNOT_ADOPT
        assert not (tmp_path / ".septacore.json").exists()

    def test_in10_the_refusal_says_what_it_could_not_do(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (tmp_path / "README.md").write_text("# just prose\n", encoding="utf-8")

        main(["--repo", str(tmp_path)])

        output = capsys.readouterr().out
        assert "no" in output.lower() and "verification" in output.lower()

    def test_in11_a_second_run_on_an_adopted_repository_is_a_no_op(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--repo", str(python_project)]) == EXIT_OK
        stamp = (python_project / ".septacore.json").stat().st_mtime_ns

        assert main(["--repo", str(python_project)]) == EXIT_OK

        assert (python_project / ".septacore.json").stat().st_mtime_ns == stamp
        assert "already adopted" in capsys.readouterr().out

    def test_in12_a_different_existing_declaration_blocks_the_write(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Somebody's hand-tuned declaration is not a merge conflict to be
        resolved silently."""
        handmade = '{"steps": [{"name": "mine", "argv": ["true"]}]}'
        (python_project / ".septacore.json").write_text(handmade, encoding="utf-8")

        assert main(["--repo", str(python_project)]) == EXIT_BLOCKED

        assert (python_project / ".septacore.json").read_text(encoding="utf-8") == handmade
        assert "--force" in capsys.readouterr().out

    def test_in12_force_is_the_way_through(self, python_project: Path) -> None:
        (python_project / ".septacore.json").write_text("{}", encoding="utf-8")

        assert main(["--repo", str(python_project), "--force"]) == EXIT_OK
        assert "steps" in json.loads(
            (python_project / ".septacore.json").read_text(encoding="utf-8")
        )

    def test_in13_a_dry_run_writes_nothing_and_prints_the_bytes(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--repo", str(python_project), "--dry-run"]) == EXIT_OK

        assert not (python_project / ".septacore.json").exists()
        assert not (python_project / ".beads").exists()
        assert '"steps"' in capsys.readouterr().out


class TestWhatItTellsTheOperator:
    def test_in14_the_census_and_the_covered_languages_are_both_printed(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """So an operator can see what adoption did and did not buy before
        trusting a green line from it."""
        (python_project / "app.ts").write_text("export const x = 1\n", encoding="utf-8")

        main(["--repo", str(python_project), "--dry-run"])
        output = capsys.readouterr().out

        assert "Python" in output
        assert "TypeScript" in output

    def test_in14_each_step_is_printed_with_its_source(
        self, python_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main(["--repo", str(python_project), "--dry-run"])
        output = capsys.readouterr().out

        assert "pyproject.toml" in output


class TestThePlanIsData:
    def test_in7_a_plan_carries_its_steps_and_their_sources(
        self, python_project: Path
    ) -> None:
        plan = plan_adoption(python_project)

        assert isinstance(plan, Plan)
        assert plan.root == python_project
        assert plan.census
        assert all(step.source for step in plan.steps)

    def test_in6_interpreter_steps_use_the_projects_own_python(
        self, python_project: Path
    ) -> None:
        """DG-10 at adoption time: the declaration must not bake in whichever
        interpreter the harness happened to be installed in."""
        plan = plan_adoption(python_project)

        pythons = {s.step.argv[0] for s in plan.steps if "-m" in s.step.argv}
        assert pythons
        assert sys.executable not in pythons


class TestItWarnsAboutAbsentLaunchers:
    def test_in14_a_launcher_absent_here_is_named_at_adoption_time(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Measured on a real project: init transcribes `task check` from a
        Taskfile, and `task` is not installed on this machine. The declaration
        is still right -- it is committed and may run elsewhere -- but the
        operator should hear it now, not as a could-not-measure later."""
        (tmp_path / "Taskfile.yml").write_text(
            "version: '3'\ntasks:\n  check:\n    cmds:\n      - echo hi\n",
            encoding="utf-8",
        )

        main(["--repo", str(tmp_path), "--dry-run"])
        output = capsys.readouterr().out

        assert "not on PATH" in output
        assert "task" in output


class TestDeclaredExitContracts:
    """IN-15: a tool whose exit contract init knows is written down.

    Provenance: septa-162, found by replaying the gate over agentlab's last 20
    commits. 16 of 20 could not be imported at all -- pytest exit 2, zero tests
    collected -- and the gate said `failed` for every one. Nothing was measured.
    """

    def test_in15_the_pytest_step_declares_pytests_exit_contract(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "tests").mkdir()
        emitted = json.loads(render(plan_adoption(tmp_path)))
        tests = [s for s in emitted["steps"] if s["name"] == "tests"]
        assert tests, "a tree with tests/ must yield a tests step"
        exit_map = tests[0].get("exit_map")
        assert exit_map, "IN-15: the contract must be emitted, not left implicit"
        # 1 is a real failure and must stay one. 2..5 mean the suite never
        # delivered a verdict.
        assert "1" not in exit_map, "a failing suite is a failure, not an absence"
        for code in ("2", "3", "4", "5"):
            assert exit_map[code] == "could-not-measure", code

    def test_in15_exit_five_is_the_zero_denominator(self, tmp_path: Path) -> None:
        """pytest returns 5 for `no tests collected`, which is GT-6 arriving
        through a tool's own exit code. Calling it a failure has the sign
        wrong; calling it a pass would be worse."""
        (tmp_path / "tests").mkdir()
        emitted = json.loads(render(plan_adoption(tmp_path)))
        tests = [s for s in emitted["steps"] if s["name"] == "tests"][0]
        assert tests["exit_map"]["5"] == "could-not-measure"

    def test_in15_the_emitted_map_survives_the_gate_loader(
        self, tmp_path: Path
    ) -> None:
        """A declaration init writes must be one the gate accepts (DG-21), and
        the step it loads must actually classify by it."""
        from septacore.gate import load_steps

        (tmp_path / "tests").mkdir()
        (tmp_path / ".septacore.json").write_text(
            render(plan_adoption(tmp_path)), encoding="utf-8"
        )
        step = [s for s in load_steps(tmp_path) if s.name == "tests"][0]
        assert step.outcome(0) == "passed"
        assert step.outcome(1) == "failed"
        assert step.outcome(2) == "could-not-measure"
        assert step.outcome(5) == "could-not-measure"

    def test_in15_an_unrecognised_tool_gets_no_invented_map(
        self, tmp_path: Path
    ) -> None:
        """IN-6/IN-7: transcription, never invention. A wrapper script init did
        not choose has an exit contract init does not know, and guessing one is
        the confident falsehood P-5 forbids."""
        (tmp_path / "scripts").mkdir()
        wrapper = tmp_path / "scripts" / "verify.sh"
        wrapper.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        emitted = json.loads(render(plan_adoption(tmp_path)))
        for step in emitted["steps"]:
            if "verify.sh" in " ".join(step["argv"]):
                assert "exit_map" not in step, "init must not invent a contract"

    def test_in15_render_stays_a_pure_function_of_the_tree(
        self, tmp_path: Path
    ) -> None:
        """IN-8 must survive the addition: same tree, same bytes."""
        (tmp_path / "tests").mkdir()
        assert render(plan_adoption(tmp_path)) == render(plan_adoption(tmp_path))
