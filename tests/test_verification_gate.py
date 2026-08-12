"""Executable form of SPEC-0010 (specs/0010-verification-gate.md).

Each test names the EARS requirement it encodes. Beads: septa-42, septa-43.

scripts/check.py is not importable by name, so it is loaded by path - the
same way tests/test_smoke_script.py loads the smoke script.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from septacore.gate import builtin_steps
from septacore.gate import main as gate_main
from septacore.skills import discover, main, violations

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_PATH = REPO_ROOT / "scripts" / "check.py"


def declare_steps(root: Path, steps: list[dict]) -> None:
    """SPEC-0012 DG-1: give the governed root its own step list."""
    (root / ".septacore.json").write_text(
        json.dumps({"steps": steps}), encoding="utf-8"
    )


@pytest.fixture
def governed_root(tmp_path: Path) -> Path:
    """PO-5: a tree the harness recognises, so the gate acts rather than refuses."""
    (tmp_path / "AGENTS.md").write_text("# constitution" + chr(10), encoding="utf-8")
    return tmp_path


def load_check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("septacore_check", CHECK_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def skills_root(tmp_path: Path) -> Path:
    """A miniature repository with one well-formed skill."""
    skill = tmp_path / ".pi" / "skills" / "tidy"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\n"
        "name: tidy\n"
        "description: Keep things tidy.\n"
        "---\n\n"
        "Run `python -m septacore.beads ready` and `python scripts/check.py`.\n",
        encoding="utf-8",
    )
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check.py").write_text("", encoding="utf-8")
    return tmp_path


class TestGateStages:
    """GT-1/GT-2/GT-3 over THE gate.

    These used to pin `scripts/check.py`'s own CHECKS list. There were three
    implementations of the gate and only one honoured a repository's
    `.septacore.json`; the anchors now sit on the list that actually runs
    (septa-95).
    """

    def test_gt1_every_stage_declares_a_name_and_a_command(
        self, tmp_path: Path
    ) -> None:
        steps = builtin_steps(tmp_path)
        assert steps, "the gate must declare its stages"
        for step in steps:
            assert isinstance(step.name, str) and step.name
            assert step.argv and all(isinstance(part, str) for part in step.argv)

    def test_gt1_the_gate_echoes_each_stage_command_before_running_it(
        self, governed_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """GT-1's literal claim: auditable without reading its source. A name
        alone does not tell an operator what ran."""
        declare_steps(governed_root, [{"name": "noop", "argv": [sys.executable, "-c", "pass"]}])

        gate_main(["--repo", str(governed_root)])

        out = capsys.readouterr().out
        assert "[check] noop:" in out, "the stage command is not echoed"
        assert "-c" in out

    def test_gt3_every_deterministic_anchor_is_in_the_sequence(
        self, tmp_path: Path
    ) -> None:
        """Removing an anchor must fail here, so the gate cannot be quietly
        narrowed. This is the mutation that previously survived all 123 tests.

        Pinned on the BUILT-IN list: DG-1 hands the step list to the governed
        repository, and SeptaCore cannot pin a foreign declaration.
        """
        joined = " ".join(" ".join(step.argv) for step in builtin_steps(tmp_path))
        for anchor in (
            "ruff",
            "septacore.memory",
            "septacore.repomap",
            "septacore.traceability",
            "septacore.skills",
            "pytest",
        ):
            assert anchor in joined, f"{anchor} is no longer a gate stage"

    def test_gt2_a_failing_stage_never_reports_green_and_exits_nonzero(
        self, governed_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The mutation that survived: never returning non-zero."""
        declare_steps(governed_root, [
            {"name": "first", "argv": [sys.executable, "-c", "pass"]},
            {"name": "second", "argv": [sys.executable, "-c", "raise SystemExit(3)"]},
        ])

        assert gate_main(["--repo", str(governed_root)]) == 1
        output = capsys.readouterr().out
        assert "second" in output
        assert "GREEN" not in output

    def test_gt2_every_applicable_stage_is_attempted(
        self, governed_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """GT-2 reversed on purpose: DG-6/DG-19's accounting is only true if
        every applicable stage was attempted. Stopping early reports '1 ran'
        out of three and calls it a verdict."""
        declare_steps(governed_root, [
            {"name": "fails", "argv": [sys.executable, "-c", "raise SystemExit(1)"]},
            {"name": "after-one", "argv": [sys.executable, "-c", "pass"]},
            {"name": "after-two", "argv": [sys.executable, "-c", "pass"]},
        ])

        gate_main(["--repo", str(governed_root)])

        assert "3 step(s) ran" in capsys.readouterr().out

    def test_gt2_all_stages_green_reports_green(
        self, governed_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        declare_steps(governed_root, [
            {"name": "only", "argv": [sys.executable, "-c", "pass"]}
        ])

        assert gate_main(["--repo", str(governed_root)]) == 0
        assert "GREEN" in capsys.readouterr().out


class TestSkillIntegrity:
    """GT-4/GT-5: skills must be well-formed and their commands must exist."""

    def test_gt4_a_well_formed_skill_passes(self, skills_root: Path) -> None:
        assert violations(skills_root) == []
        assert [s.name for s in discover(skills_root)] == ["tidy"]

    def test_gt4_missing_manifest_is_a_violation(self, skills_root: Path) -> None:
        (skills_root / ".pi" / "skills" / "orphan").mkdir()
        found = violations(skills_root)
        assert any("orphan" in v and "SKILL.md" in v for v in found)

    def test_gt4_frontmatter_must_declare_name_and_description(
        self, skills_root: Path
    ) -> None:
        manifest = skills_root / ".pi" / "skills" / "tidy" / "SKILL.md"
        manifest.write_text("---\nname: tidy\n---\n\nBody.\n", encoding="utf-8")
        assert any("description" in v for v in violations(skills_root))

    def test_gt4_name_must_match_its_directory(self, skills_root: Path) -> None:
        manifest = skills_root / ".pi" / "skills" / "tidy" / "SKILL.md"
        manifest.write_text(
            "---\nname: untidy\ndescription: x\n---\n\nBody.\n", encoding="utf-8"
        )
        found = violations(skills_root)
        assert any("untidy" in v and "tidy" in v for v in found)

    def test_gt5_a_cited_module_that_does_not_exist_is_a_violation(
        self, skills_root: Path
    ) -> None:
        """The defect class this exists for: a skill naming something unreal."""
        manifest = skills_root / ".pi" / "skills" / "tidy" / "SKILL.md"
        manifest.write_text(
            "---\nname: tidy\ndescription: x\n---\n\n"
            "Run `python -m septacore.nonexistent list`.\n",
            encoding="utf-8",
        )
        found = violations(skills_root)
        assert any("septacore.nonexistent" in v for v in found)

    def test_gt5_a_cited_script_that_does_not_exist_is_a_violation(
        self, skills_root: Path
    ) -> None:
        manifest = skills_root / ".pi" / "skills" / "tidy" / "SKILL.md"
        manifest.write_text(
            "---\nname: tidy\ndescription: x\n---\n\n"
            "Run `python scripts/absent.py`.\n",
            encoding="utf-8",
        )
        assert any("scripts/absent.py" in v for v in violations(skills_root))

    def test_gt5_this_repository_has_sound_skills(self) -> None:
        """The gate applied to SeptaCore itself."""
        assert violations(REPO_ROOT) == []

    def test_gt6_no_skills_is_not_measured_not_green(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A zero denominator is not a pass. Only reachable from outside
        SeptaCore, where .pi/skills is never empty."""
        assert main(["--root", str(tmp_path)]) == 1
        output = capsys.readouterr().out
        assert "GREEN" not in output
        assert "NOT MEASURED" in output

    def test_gt4_gt5_main_reports_and_propagates(
        self, skills_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["--root", str(skills_root)]) == 0
        assert "GREEN" in capsys.readouterr().out
        (skills_root / ".pi" / "skills" / "broken").mkdir()
        assert main(["--root", str(skills_root)]) == 1
        assert "broken" in capsys.readouterr().out


class TestNoVacuousGreen:
    """GT-6 across every stage that can measure nothing.

    None of these is reachable from inside SeptaCore: specs/ and .pi/skills/
    are never empty here, and MEMORY.md/USER.md are never blank. They were
    found by pointing the stages at a directory that is not this repository.
    """

    def test_gt6_traceability_with_no_requirements_is_not_measured(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.traceability import main as traceability_main

        (tmp_path / "specs").mkdir()
        (tmp_path / "tests").mkdir()
        assert traceability_main(["--root", str(tmp_path)]) == 1
        output = capsys.readouterr().out
        assert "GREEN" not in output
        assert "NOT MEASURED" in output

    def test_gt6_core_memory_with_empty_manifests_is_not_measured(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        from septacore.memory import main as memory_main

        (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
        (tmp_path / "USER.md").write_text("   \n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        assert memory_main([]) == 1
        output = capsys.readouterr().out
        assert "GREEN" not in output


class TestTheSameGateEverywhere:
    """SPEC-0010 GT-7, bead septa-95.

    ADR-0002's same-gate invariant after SPEC-0012 DG-10. The gate stopped
    using `sys.executable` and now resolves an interpreter under the governed
    root, so a CI job that installs into the runner's ambient Python and then
    invokes the gate measures nothing at all.
    """

    WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "check.yml"

    def test_gt7_ci_creates_the_interpreter_the_gate_resolves(self) -> None:
        from septacore.gate import VENV_LAYOUTS

        workflow = self.WORKFLOW.read_text(encoding="utf-8")
        roots = {layout[0] for layout in VENV_LAYOUTS}

        assert any(f"venv {root}" in workflow or f"venv {root}\n" in workflow
                   for root in roots), (
            "CI does not create an environment the gate can resolve; every "
            "Python stage would report could-not-measure"
        )

    def test_gt7_ci_invokes_the_gate_through_that_interpreter(self) -> None:
        """Creating the environment is not enough: the install and the gate
        must both go through it, or the gate resolves an empty venv."""
        workflow = self.WORKFLOW.read_text(encoding="utf-8")
        # Only invocations, never prose: the workflow's own header comment
        # names scripts/check.py while explaining the same-gate invariant.
        gate_lines = [
            line for line in workflow.splitlines()
            if "scripts/check.py" in line and line.lstrip().startswith("run:")
        ]

        assert gate_lines, "CI does not run the gate at all"
        for line in gate_lines:
            assert ".venv" in line, f"CI runs the gate outside the venv: {line.strip()}"
