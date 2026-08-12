"""Executable form of SPEC-0010 (specs/0010-verification-gate.md).

Each test names the EARS requirement it encodes. Beads: septa-42, septa-43.

scripts/check.py is not importable by name, so it is loaded by path - the
same way tests/test_smoke_script.py loads the smoke script.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from septacore.skills import discover, main, violations

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_PATH = REPO_ROOT / "scripts" / "check.py"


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
    """GT-1/GT-2/GT-3: the gate's own contract."""

    def test_gt1_every_stage_declares_a_name_and_a_command(self) -> None:
        check = load_check()
        assert check.CHECKS, "the gate must declare its stages"
        for name, command in check.CHECKS:
            assert isinstance(name, str) and name
            assert isinstance(command, list) and command

    def test_gt3_every_deterministic_anchor_is_in_the_sequence(self) -> None:
        """Removing an anchor must fail here, so the gate cannot be quietly
        narrowed. This is the mutation that previously survived all 123 tests."""
        check = load_check()
        joined = " ".join(" ".join(command) for _, command in check.CHECKS)
        for anchor in (
            "ruff",
            "septacore.memory",
            "septacore.repomap",
            "septacore.traceability",
            "septacore.skills",
            "pytest",
        ):
            assert anchor in joined, f"{anchor} is no longer a gate stage"

    def test_gt2_a_failing_stage_stops_the_gate_and_propagates(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The other mutation that survived: never returning non-zero."""
        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        check = load_check()
        calls: list[str] = []

        class Result:
            def __init__(self, code: int) -> None:
                self.returncode = code

        def fake_run(command: list[str], **_: object) -> Result:
            calls.append(command[-1])
            return Result(3 if len(calls) == 2 else 0)

        monkeypatch.setattr(check.subprocess, "run", fake_run)
        monkeypatch.setattr(
            check, "CHECKS", [("first", ["a"]), ("second", ["b"]), ("third", ["c"])]
        )

        # Explicit argv AND explicit --repo. A bare main() parses sys.argv,
        # which under pytest is pytest's own command line; and without --repo
        # the root resolution shells out to git, which the fake run above
        # would intercept.
        argv = ["--repo", str(tmp_path)]
        assert check.main(argv) == 3, "the failing stage's exit code must propagate"
        assert calls == ["a", "b"], "the gate must stop at the failing stage"
        output = capsys.readouterr().out
        assert "second" in output
        assert "GREEN" not in output

    def test_gt2_all_stages_green_reports_green(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        check = load_check()

        class Result:
            returncode = 0

        monkeypatch.setattr(check.subprocess, "run", lambda *a, **k: Result())
        monkeypatch.setattr(check, "CHECKS", [("only", ["x"])])
        assert check.main(["--repo", str(tmp_path)]) == 0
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
