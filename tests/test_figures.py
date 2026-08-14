"""Executable form of SPEC-0015 (specs/0015-published-figures.md).

Each test names the EARS requirement it encodes (FG-1 .. FG-4, FG-10 .. FG-12).
Bead: septa-143.

The skeleton fixture copies the parts of this repository the producers read,
so a test can move the tree underneath a published figure and watch the stage
go RED -- which is the whole contract, and cannot be exercised against a tree
the test is forbidden to modify.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from septacore.figures import (
    FIGURES_MD,
    REGENERATE_COMMAND,
    Figures,
    ProducerError,
    main,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_COPIED = ("src", "specs")
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")
# The real tests/ tree is deliberately NOT copied: the producers only need a
# tests directory to exist, and parsing 5,000 lines of test AST once per test
# would put twenty seconds on the suite for no additional coverage.
_STUB_TEST = "def test_placeholder() -> None:\n    assert True\n"


@pytest.fixture()
def skeleton(tmp_path: Path) -> Path:
    """A copy of everything the producers read, safe to mutate."""
    for name in _COPIED:
        shutil.copytree(REPO_ROOT / name, tmp_path / name, ignore=_IGNORE)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_placeholder.py").write_text(_STUB_TEST, encoding="utf-8")
    shutil.copy(REPO_ROOT / "AGENTS.md", tmp_path / "AGENTS.md")
    Figures(root=tmp_path).write()
    return tmp_path


@pytest.fixture()
def figures() -> Figures:
    return Figures(root=REPO_ROOT)


class TestTheManifest:
    def test_fg1_render_is_deterministic(self, figures: Figures) -> None:
        assert figures.render() == figures.render()

    def test_fg1_producers_are_callables_not_shell_strings(
        self, figures: Figures
    ) -> None:
        """Article V: the gate already executes declared commands, and widening
        that surface for a documentation problem is the wrong trade."""
        for figure in figures.figures():
            assert callable(figure.compute), figure.key
            assert isinstance(figure.producer, str) and figure.producer

    def test_fg2_every_row_names_key_quantity_value_unit_and_producer(
        self, figures: Figures
    ) -> None:
        rendered = figures.render()
        for figure, value in figures.rows():
            assert f"`{figure.key}`" in rendered
            assert figure.quantity in rendered
            assert figure.unit in rendered
            assert str(value) in rendered

    def test_fg2_manifest_is_committed_at_the_root(self, figures: Figures) -> None:
        assert figures.path() == REPO_ROOT / FIGURES_MD
        assert figures.path().is_file(), f"run: {REGENERATE_COMMAND}"

    def test_fg4_the_manifest_states_its_scope_in_the_negative(
        self, figures: Figures
    ) -> None:
        """Failure 5 was a bolded warranty over eleven rows that was true of
        eight. A generated index is read as a completeness warranty."""
        rendered = figures.render().lower()
        assert "warrants nothing" in rendered
        assert "not a census of every number" in rendered


class TestFreshnessGate:
    def test_fg3_committed_manifest_matches_the_tree(self, figures: Figures) -> None:
        assert not figures.is_stale(), f"FIGURES.md is stale; run: {REGENERATE_COMMAND}"

    def test_fg3_gate_passes_on_this_repository(self) -> None:
        assert main(["--check", "--root", str(REPO_ROOT)]) == 0

    def test_fg3_a_figure_that_no_longer_matches_its_command_is_red(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """THE contract. FIGURES.md is correct; the tree then moves underneath
        one published figure, and the stage must go RED naming the fix.

        This is failure 1 (README said 142 while the gate printed 148) in the
        smallest form that reproduces it.
        """
        assert main(["--check", "--root", str(skeleton)]) == 0

        agents = skeleton / "AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8") + "\n## Article XI — Invented\n",
            encoding="utf-8",
        )

        assert main(["--check", "--root", str(skeleton)]) == 1
        out = capsys.readouterr().out
        assert "RED" in out
        assert REGENERATE_COMMAND in out

    def test_fg3_missing_manifest_is_stale_rather_than_crashing(
        self, skeleton: Path
    ) -> None:
        (skeleton / FIGURES_MD).unlink()
        assert Figures(root=skeleton).is_stale()

    def test_fg3_write_makes_it_green_again(self, skeleton: Path) -> None:
        agents = skeleton / "AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8") + "\n## Article XI — Invented\n",
            encoding="utf-8",
        )
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert main(["--write", "--root", str(skeleton)]) == 0
        assert main(["--check", "--root", str(skeleton)]) == 0


class TestItRefusesRatherThanInvents:
    def test_fg10_a_repository_it_cannot_measure_is_refused(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The producers name this repository's own quantities. Pointed
        elsewhere they would render a table about a repository that does not
        exist -- RM-9's defect, one module over."""
        (tmp_path / "src").mkdir()
        assert main(["--write", "--root", str(tmp_path)]) == 2
        assert not (tmp_path / FIGURES_MD).exists()
        assert "could not measure" in capsys.readouterr().out.lower()

    def test_fg10_the_check_mode_refuses_too(self, tmp_path: Path) -> None:
        assert main(["--check", "--root", str(tmp_path)]) == 2

    def test_fg11_a_repository_with_no_manifest_is_not_applicable(
        self, tmp_path: Path
    ) -> None:
        """DG-4: a small governed project does not acquire this ceremony by
        being governed. The step must never be RED there -- it must not run."""
        from septacore.gate import builtin_steps

        steps = [s for s in builtin_steps(tmp_path) if "figures" in s.name]
        assert len(steps) == 1, "the gate declares no figures step"
        assert FIGURES_MD in steps[0].requires
        assert not steps[0].applicable(tmp_path)
        (tmp_path / FIGURES_MD).write_text("x", encoding="utf-8")
        assert steps[0].applicable(tmp_path)

    def test_fg12_a_producer_that_raises_names_the_key(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """RM-10's rule: a quantity that cannot be measured is a fact about the
        repository, and swallowing it publishes a table with a hole in it."""
        (skeleton / "specs" / "adr" / "0009-the-plateau.md").unlink()
        with pytest.raises(ProducerError, match="plateau"):
            Figures(root=skeleton).rows()
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert "plateau" in capsys.readouterr().out
