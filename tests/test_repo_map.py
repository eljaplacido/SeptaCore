"""Executable form of SPEC-0006 (specs/0006-repository-map.md).

Each test names the EARS requirement it encodes (RM-1 .. RM-8).
Bead: septa-13.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.agents.base import SeptaAgent, generative
from septacore.repomap import LLMS_TXT, MAX_CHARS, RepoMap

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def repo_map() -> RepoMap:
    return RepoMap(root=REPO_ROOT)


class TestScanning:
    def test_rm1_render_is_deterministic(self, repo_map: RepoMap) -> None:
        assert repo_map.render() == repo_map.render()

    def test_rm2_every_module_appears_with_its_purpose(self, repo_map: RepoMap) -> None:
        names = {entry.name for entry in repo_map.modules()}
        assert {"beads", "memory", "repomap", "strategies"} <= names
        assert "agents/base" in names, "nested packages must be mapped too"
        purposes = {e.name: e.purpose for e in repo_map.modules()}
        assert "NOOA" in purposes["agents/base"]
        assert all(purposes.values()), "a module with no docstring is unmapped"

    def test_rm2_module_names_are_real_importable_paths(self, repo_map: RepoMap) -> None:
        """The whole point: names here must resolve to real importable paths."""
        package = REPO_ROOT / "src" / "septacore"
        for entry in repo_map.modules():
            module = package / f"{entry.name}.py"
            subpackage = package / entry.name / "__init__.py"
            assert module.is_file() or subpackage.is_file(), entry.name

    def test_rm3_specs_and_adrs_are_listed(self, repo_map: RepoMap) -> None:
        names = {entry.name for entry in repo_map.specifications()}
        assert "SPEC-0006" in names
        assert "ADR-0003" in names
        titles = {e.name: e.purpose for e in repo_map.specifications()}
        assert "Repository Map" in titles["SPEC-0006"]

    def test_rm4_render_states_the_gate_and_ledger_commands(
        self, repo_map: RepoMap
    ) -> None:
        rendered = repo_map.render()
        assert "python scripts/check.py" in rendered
        assert "python -m septacore.beads" in rendered


class TestFreshnessGate:
    def test_rm5_llms_txt_is_committed_at_the_root(self, repo_map: RepoMap) -> None:
        assert repo_map.path() == REPO_ROOT / LLMS_TXT
        assert repo_map.path().is_file(), "run: python -m septacore.repomap --write"

    def test_rm6_committed_map_matches_the_tree(self, repo_map: RepoMap) -> None:
        assert not repo_map.is_stale(), (
            "llms.txt is stale; run: python -m septacore.repomap --write"
        )

    def test_rm6_a_modified_map_is_detected_as_stale(self, tmp_path: Path) -> None:
        (tmp_path / "src" / "septacore").mkdir(parents=True)  # RM-9: mappable
        stale = RepoMap(root=tmp_path)
        stale.path().write_text("not the real map", encoding="utf-8")
        assert stale.is_stale()

    def test_rm6_missing_map_is_stale_rather_than_crashing(self, tmp_path: Path) -> None:
        (tmp_path / "src" / "septacore").mkdir(parents=True)  # RM-9: mappable
        assert RepoMap(root=tmp_path).is_stale()

    def test_rm7_render_stays_within_the_cap(self, repo_map: RepoMap) -> None:
        assert len(repo_map.render()) <= MAX_CHARS

    def test_rm6_rm7_gate_passes_on_this_repository(self) -> None:
        from septacore.repomap import main

        assert main(["--check", "--root", str(REPO_ROOT)]) == 0

    def test_rm6_gate_fails_loudly_on_a_stale_map(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.repomap import main

        (tmp_path / "src" / "septacore").mkdir(parents=True)  # RM-9: mappable
        (tmp_path / LLMS_TXT).write_text("stale", encoding="utf-8")
        assert main(["--check", "--root", str(tmp_path)]) == 1
        assert "septacore.repomap --write" in capsys.readouterr().out


class TestInjection:
    def test_rm8_repo_map_travels_with_every_generative_call(self) -> None:
        """The measured friction: agents planned against files that do not exist."""
        captured: list[object] = []

        class Recorder:
            def complete(self, call: object) -> str:
                captured.append(call)
                return "ok"

        class Mapped(SeptaAgent):
            """An agent that can see its repository."""

            @generative
            def decide(self) -> str:
                """Decide something."""
                ...

        agent = Mapped(strategy=Recorder(), repo_map=RepoMap(root=REPO_ROOT))
        agent.decide()

        call = captured[0]
        assert "strategies" in call.repo_map  # type: ignore[attr-defined]
        assert "llm_strategy" not in call.repo_map  # type: ignore[attr-defined]

    def test_rm8_absent_map_leaves_the_field_empty(self) -> None:
        captured: list[object] = []

        class Recorder:
            def complete(self, call: object) -> str:
                captured.append(call)
                return "ok"

        class Unmapped(SeptaAgent):
            """An agent with no repository map bound."""

            @generative
            def decide(self) -> str:
                """Decide something."""
                ...

        Unmapped(strategy=Recorder()).decide()
        assert captured[0].repo_map == ""  # type: ignore[attr-defined]

    def test_rm8_map_is_wiring_not_operational_state(self) -> None:
        """Injected collaborators must stay out of state snapshots (Article II)."""
        agent = SeptaAgent(repo_map=RepoMap(root=REPO_ROOT))
        assert "repo_map" not in agent.snapshot_state()


class TestItRefusesRatherThanInvents:
    """RM-9/RM-10, beads septa-79 and septa-17."""

    def test_rm9_a_repository_it_cannot_describe_is_refused(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The renderer hardcodes this repository's shape. Pointed elsewhere it
        produced all of it with an empty module list and exited 0 -- a file
        describing a repository that does not exist, written into somebody's
        tree and injected into every model call thereafter."""
        from septacore.repomap import main

        (tmp_path / "src").mkdir()

        assert main(["--write", "--root", str(tmp_path)]) == 2
        assert not (tmp_path / "llms.txt").exists()
        assert "could not measure" in capsys.readouterr().out.lower()

    def test_rm9_the_check_mode_refuses_too(self, tmp_path: Path) -> None:
        from septacore.repomap import main

        assert main(["--check", "--root", str(tmp_path)]) == 2

    def test_rm10_an_unparseable_module_fails_loudly(self, tmp_path: Path) -> None:
        """A module that does not compile is a fact about the repository, and
        swallowing it maps a broken tree as a healthy one."""
        from septacore.repomap import RepoMap, UnmappableRepository

        package = tmp_path / "src" / "septacore"
        package.mkdir(parents=True)
        (package / "broken.py").write_text("def (:\n", encoding="utf-8")

        with pytest.raises(UnmappableRepository, match="broken.py"):
            RepoMap(root=tmp_path).modules()
