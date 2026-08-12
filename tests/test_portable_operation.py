"""Executable form of SPEC-0011 (specs/0011-portable-operation.md).

Each test names the EARS requirement it encodes. Beads: septa-46, septa-36.

These are the first tests in the repository that exercise the harness against
a tree that is NOT SeptaCore. Every defect they cover was unobservable from
the inside.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from septacore.beads import BeadsLedger, default_ledger_path
from septacore.repo import (
    ENV_VAR,
    UngovernedRepositoryError,
    missing_markers,
    require_governed,
    resolve_root,
)


@pytest.fixture()
def governed(tmp_path: Path) -> Path:
    """A minimal repository the harness would recognise."""
    (tmp_path / "AGENTS.md").write_text("# Constitution\n", encoding="utf-8")
    (tmp_path / "specs").mkdir()
    beads = tmp_path / ".beads"
    beads.mkdir()
    (beads / "issues.jsonl").write_text("", encoding="utf-8")
    return tmp_path


class TestRootResolution:
    def test_po1_explicit_argument_wins(self, tmp_path: Path) -> None:
        assert resolve_root(tmp_path, env={ENV_VAR: "/nowhere"}) == tmp_path.resolve()

    def test_po1_environment_beats_cwd(self, tmp_path: Path) -> None:
        target = tmp_path / "target"
        target.mkdir()
        other = tmp_path / "other"
        other.mkdir()
        assert resolve_root(env={ENV_VAR: str(target)}, cwd=other) == target.resolve()

    def test_po1_uses_the_git_toplevel_when_it_is_itself_governed(
        self, tmp_path: Path
    ) -> None:
        """A governed Git root is selected from a subdirectory. PO-6 is what
        makes the 'itself governed' qualifier load-bearing."""
        subprocess.run(
            ["git", "init", "-q", str(tmp_path)],
            check=True, capture_output=True, stdin=subprocess.DEVNULL,
        )
        (tmp_path / "AGENTS.md").write_text("# Constitution\n", encoding="utf-8")
        nested = tmp_path / "a" / "b"
        nested.mkdir(parents=True)
        assert resolve_root(env={}, cwd=nested) == tmp_path.resolve()

    def test_po1_falls_back_to_cwd_outside_a_git_tree(self, tmp_path: Path) -> None:
        assert resolve_root(env={}, cwd=tmp_path) == tmp_path.resolve()

    def test_po1_prefers_the_nearest_governed_ancestor(self, governed: Path) -> None:
        nested = governed / "src" / "deep"
        nested.mkdir(parents=True)
        assert resolve_root(env={}, cwd=nested) == governed.resolve()

    def test_po6_an_ungoverned_enclosing_git_repository_is_not_selected(
        self, tmp_path: Path
    ) -> None:
        """The hazard this requirement exists for, reproduced exactly.

        On the machine this was written, `C:\\Users` is a Git working tree, so
        an unconditional git-toplevel fallback resolved to the operator's
        entire home directory from anywhere beneath it.
        """
        subprocess.run(
            ["git", "init", "-q", str(tmp_path)],
            check=True, capture_output=True, stdin=subprocess.DEVNULL,
        )
        project = tmp_path / "unrelated" / "project"
        project.mkdir(parents=True)

        resolved = resolve_root(env={}, cwd=project)
        assert resolved == project.resolve(), "must not escape into the enclosing repo"
        assert resolved != tmp_path.resolve()

    def test_po1_never_derives_the_root_from_the_installed_module(
        self, tmp_path: Path
    ) -> None:
        """The defect this specification exists for: installed into a
        virtualenv, `__file__` points at the virtualenv."""
        import septacore.repo as repo_module

        installed = Path(repo_module.__file__).resolve().parent
        resolved = resolve_root(env={}, cwd=tmp_path)
        assert resolved == tmp_path.resolve()
        assert installed not in resolved.parents
        assert resolved != installed


class TestLedgerLocation:
    def test_po3_ledger_is_under_the_resolved_root(self, governed: Path) -> None:
        assert default_ledger_path(governed) == governed / ".beads" / "issues.jsonl"

    def test_po3_a_second_repository_gets_its_own_ledger(
        self, governed: Path, tmp_path: Path
    ) -> None:
        """Two projects governed by one installed harness must not share a
        ledger, which is what resolving from __file__ produced."""
        other = tmp_path / "second"
        (other / ".beads").mkdir(parents=True)
        (other / ".beads" / "issues.jsonl").write_text("", encoding="utf-8")

        first = BeadsLedger(path=default_ledger_path(governed))
        second = BeadsLedger(path=default_ledger_path(other))
        assert first.path != second.path

        first.create(type="task", title="only in the first", provenance="test")
        assert [b.title for b in first.load()] == ["only in the first"]
        assert second.load() == []


class TestGovernedMarkers:
    def test_po5_a_governed_repository_passes(self, governed: Path) -> None:
        assert missing_markers(governed) != []  # scripts/check.py absent, fine
        require_governed(governed)  # must not raise

    def test_po5_an_ungoverned_tree_is_refused(self, tmp_path: Path) -> None:
        """A repository the harness was never installed into is NOT MEASURED,
        not green - GT-6 applied at the root level."""
        with pytest.raises(
            UngovernedRepositoryError, match="never installed here"
        ):
            require_governed(tmp_path)

    def test_po5_this_repository_is_governed(self) -> None:
        require_governed(Path(__file__).resolve().parent.parent)


class TestGateTargeting:
    """PO-2/PO-4: the gate must be able to govern a repository it is not in."""

    def load_check(self):
        import importlib.util

        path = Path(__file__).resolve().parent.parent / "scripts" / "check.py"
        spec = importlib.util.spec_from_file_location("septacore_check_po", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_po2_every_stage_entry_point_accepts_an_explicit_root(
        self, governed: Path
    ) -> None:
        from septacore.repomap import main as repomap_main
        from septacore.skills import main as skills_main
        from septacore.traceability import main as traceability_main

        # Each accepts --root and acts on it rather than on its own checkout.
        for entry in (repomap_main, traceability_main, skills_main):
            entry(["--root", str(governed)])  # must not raise

    @staticmethod
    def _declare(root: Path, steps: list[dict]) -> None:
        import json

        (root / ".septacore.json").write_text(
            json.dumps({"steps": steps}), encoding="utf-8"
        )

    def test_po2_the_gate_accepts_an_explicit_repository(
        self, governed: Path
    ) -> None:
        import sys as _sys

        check = self.load_check()
        self._declare(governed, [{"name": "noop", "argv": [_sys.executable, "-c", "pass"]}])

        assert check.main(["--repo", str(governed)]) == 0

    def test_po4_stages_run_against_the_resolved_root_and_it_is_printed(
        self, governed: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The defect: every stage ran with cwd=SeptaCore, so the gate
        verified itself and reported GREEN about somebody else's tree."""
        import sys as _sys

        from septacore import gate

        check = self.load_check()
        seen: list[Path] = []

        def fake_run(cmd, cwd=None, **kwargs):
            seen.append(Path(cwd))
            return type("R", (), {"returncode": 0})()

        self._declare(governed, [
            {"name": "a", "argv": [_sys.executable, "-c", "pass"]},
            {"name": "b", "argv": [_sys.executable, "-c", "pass"]},
        ])
        monkeypatch.setattr(gate.subprocess, "run", fake_run)

        assert check.main(["--repo", str(governed)]) == 0
        assert seen == [governed.resolve(), governed.resolve()]
        assert str(governed.resolve()) in capsys.readouterr().out

    def test_po5_the_gate_refuses_an_ungoverned_tree(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.gate import EXIT_COULD_NOT_MEASURE

        check = self.load_check()
        # DG-7: refusing to measure is exit 2, never exit 1 -- "I could not
        # tell" and "your code is wrong" are different answers (septa-103).
        assert check.main(["--repo", str(tmp_path)]) == EXIT_COULD_NOT_MEASURE
        output = capsys.readouterr().out
        assert "NOT MEASURED" in output
        assert "GREEN" not in output


class TestConsoleEntryPoint:
    """PO-7..PO-10: the operator-facing surface."""

    def test_po7_the_entry_point_is_declared_for_installation(self) -> None:
        """Parsed as text, not with tomllib.

        `requires-python` is >=3.10 and CI runs 3.10, where tomllib does not
        exist -- USER.md carries that warning and this test violated it. A
        TOML dependency for one assertion would also break ADR-0001's
        zero-runtime-dependency stance.
        """
        config = (
            Path(__file__).resolve().parent.parent / "pyproject.toml"
        ).read_text(encoding="utf-8")
        assert "[project.scripts]" in config
        assert 'septacore = "septacore.cli:main"' in config

    def test_po7_there_is_one_gate_implementation(self) -> None:
        """Two entry points to one gate must not drift apart -- and the way to
        guarantee that is for there to be nothing to drift.

        There were three: scripts/check.py's CHECKS, cli's GATE_STAGES, and
        septacore.gate. Only the third honoured a repository's own
        .septacore.json, and it was the one neither operator-facing entry point
        used (septa-95).
        """
        import importlib.util

        from septacore import cli
        from septacore.gate import main as gate_main

        assert not hasattr(cli, "GATE_STAGES")
        assert not hasattr(cli, "_run_gate")

        path = Path(__file__).resolve().parent.parent / "scripts" / "check.py"
        spec = importlib.util.spec_from_file_location("septacore_check_cli", path)
        assert spec is not None and spec.loader is not None
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)

        assert not hasattr(script, "CHECKS")
        assert script.main is gate_main, "the script is not the gate"

    def test_po8_subcommands_act_on_the_resolved_root(
        self, governed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        assert cli_main(["--repo", str(governed), "ready"]) == 0
        assert str(governed.resolve()) in capsys.readouterr().out

    def test_po9_claim_reaches_in_progress(self, governed: Path) -> None:
        """Work in flight was invisible: a bead went ready -> closed in one
        step because no sanctioned command reached in_progress."""
        from septacore.beads import BeadsLedger
        from septacore.cli import main as cli_main

        ledger = BeadsLedger(path=governed / ".beads" / "issues.jsonl")
        bead = ledger.create(type="task", title="claimable", provenance="test")

        assert cli_main(["--repo", str(governed), "claim", bead.id]) == 0
        assert ledger.get(bead.id).status == "in_progress"
        assert bead.id not in [b.id for b in ledger.ready()]

    def test_po10_the_governed_root_is_reported(
        self, governed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        cli_main(["--repo", str(governed), "list"])
        assert f"repository: {governed.resolve()}" in capsys.readouterr().out

    def test_po8_an_ungoverned_repository_is_refused(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        # DG-7: refusing to measure is 2, never 1 (septa-103).
        assert cli_main(["--repo", str(tmp_path), "ready"]) == 2
        assert "NOT MEASURED" in capsys.readouterr().out

    def test_po8_repo_is_accepted_after_the_subcommand_too(
        self, governed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Found by using it: --repo only worked BEFORE the subcommand, which
        is not where a person types it."""
        from septacore.cli import main as cli_main

        assert cli_main(["ready", "--repo", str(governed)]) == 0
        assert str(governed.resolve()) in capsys.readouterr().out

    def test_po8_both_flag_positions_resolve_the_same_root(
        self, governed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        cli_main(["--repo", str(governed), "list"])
        before = capsys.readouterr().out.splitlines()[0]
        cli_main(["list", "--repo", str(governed)])
        after = capsys.readouterr().out.splitlines()[0]
        assert before == after


class TestDogfoodDefects:
    """PO-11/PO-12: found by pointing the harness at the operator's own
    projects. Neither was reachable from inside SeptaCore."""

    def test_po11_the_walk_up_does_not_ascend_past_the_git_toplevel(
        self, tmp_path: Path
    ) -> None:
        """A directory merely NAMED specs/ in an unrelated ancestor captured
        the resolution, because the walk-up returned before PO-6's guard."""
        outer = tmp_path / "outer"
        (outer / "specs").mkdir(parents=True)
        inner = outer / "innerproject"
        deep = inner / "backend" / "app"
        deep.mkdir(parents=True)
        subprocess.run(
            ["git", "init", "-q", str(inner)],
            check=True, capture_output=True, stdin=subprocess.DEVNULL,
        )

        resolved = resolve_root(env={}, cwd=deep)
        assert resolved != outer.resolve(), "must not escape past the git toplevel"
        assert outer.resolve() not in [resolved, *resolved.parents[:0]]

    def test_po11_a_governed_ancestor_inside_the_tree_is_still_found(
        self, tmp_path: Path
    ) -> None:
        """The bound must not break the legitimate case."""
        project = tmp_path / "project"
        (project / "specs").mkdir(parents=True)
        deep = project / "src" / "pkg"
        deep.mkdir(parents=True)
        subprocess.run(
            ["git", "init", "-q", str(project)],
            check=True, capture_output=True, stdin=subprocess.DEVNULL,
        )
        assert resolve_root(env={}, cwd=deep) == project.resolve()

    def test_po12_memory_reports_on_the_root_it_was_given(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """It printed the target root and then reported GREEN about
        9,000-character manifests, having measured SeptaCore's own."""
        from septacore.memory import main as memory_main

        (tmp_path / "MEMORY.md").write_text("x" * 9000, encoding="utf-8")
        (tmp_path / "USER.md").write_text("y" * 5000, encoding="utf-8")
        assert memory_main(["--root", str(tmp_path)]) == 1
        output = capsys.readouterr().out
        assert "GREEN" not in output
        assert "9000" in output

    def test_po12_the_cli_passes_the_root_to_every_inspecting_subcommand(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        (tmp_path / "AGENTS.md").write_text("# c\n", encoding="utf-8")
        (tmp_path / "MEMORY.md").write_text("x" * 9000, encoding="utf-8")
        (tmp_path / "USER.md").write_text("y" * 5000, encoding="utf-8")
        assert cli_main(["memory", "--repo", str(tmp_path)]) == 2
        assert "GREEN" not in capsys.readouterr().out


class TestInstalledNessIsProof:
    """PO-13, bead septa-92.

    Both of the operator's real target projects carry AGENTS.md for Claude
    Code, Cursor and OpenCode. `require_governed` passed on that alone, and the
    built-in stages then ran against repositories that had never heard of this
    harness -- which is how the DG-14 false GREEN and the DG-10 interpreter
    defect were reachable at all.
    """

    def test_po13_a_shared_filename_is_not_proof_of_installation(
        self, tmp_path: Path
    ) -> None:
        from septacore.repo import UngovernedRepositoryError, require_governed

        (tmp_path / "AGENTS.md").write_text("# for another harness\n", encoding="utf-8")
        (tmp_path / "specs").mkdir()

        with pytest.raises(UngovernedRepositoryError):
            require_governed(tmp_path)

    def test_po13_a_declaration_is_proof(self, tmp_path: Path) -> None:
        from septacore.repo import require_governed

        (tmp_path / ".septacore.json").write_text("{}", encoding="utf-8")

        require_governed(tmp_path)  # must not raise

    def test_po13_a_ledger_is_proof(self, tmp_path: Path) -> None:
        """SeptaCore's own repository has no .septacore.json; it is governed
        because it carries the ledger."""
        from septacore.repo import require_governed

        (tmp_path / ".beads").mkdir()

        require_governed(tmp_path)  # must not raise

    def test_po13_the_refusal_names_the_remedy(self, tmp_path: Path) -> None:
        from septacore.repo import UngovernedRepositoryError, require_governed

        (tmp_path / "AGENTS.md").write_text("# x\n", encoding="utf-8")

        with pytest.raises(UngovernedRepositoryError) as raised:
            require_governed(tmp_path)

        assert "septacore init" in str(raised.value)

    def test_po13_resolution_may_still_use_the_generic_markers(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Finding where a project's root IS remains a different question from
        whether the harness was ever installed into it."""
        from septacore.repo import resolve_root

        project = tmp_path / "project"
        (project / "sub").mkdir(parents=True)
        (project / "AGENTS.md").write_text("# x\n", encoding="utf-8")
        monkeypatch.chdir(project / "sub")

        assert resolve_root(None) == project.resolve()


class TestMarkersMatchExactly:
    """PO-14, bead septa-80.

    `Path.exists()` answers the filesystem's question, not the harness's. On
    NTFS a directory containing `agents.md` or `.Beads/` satisfies every marker
    test, so a repository can be claimed as governed by a file whose name
    merely resembles one.
    """

    def test_po14_a_case_variant_marker_does_not_prove_installation(
        self, tmp_path: Path
    ) -> None:
        from septacore.repo import UngovernedRepositoryError, require_governed

        (tmp_path / ".SEPTACORE.JSON").write_text("{}", encoding="utf-8")

        with pytest.raises(UngovernedRepositoryError):
            require_governed(tmp_path)

    def test_po14_the_exact_name_still_counts(self, tmp_path: Path) -> None:
        from septacore.repo import require_governed

        (tmp_path / ".septacore.json").write_text("{}", encoding="utf-8")

        require_governed(tmp_path)  # must not raise

    def test_po14_a_case_variant_directory_does_not_count(
        self, tmp_path: Path
    ) -> None:
        from septacore.repo import UngovernedRepositoryError, require_governed

        (tmp_path / ".Beads").mkdir()

        with pytest.raises(UngovernedRepositoryError):
            require_governed(tmp_path)
