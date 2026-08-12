"""Executable form of SPEC-0008 (specs/0008-mutation-gate.md).

Bead: septa-19. The runner is exercised through an injected test-runner seam,
for the same reason PS-10 injects the subprocess runner: the gate must be able
to verify the mutation harness without spending minutes running pytest once
per mutant.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.mutation import (
    CATALOG,
    Mutant,
    MutantNotFound,
    covered_requirements,
    main,
    run_catalog,
)


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "thing.py").write_text(
        "def applicable():\n    return check_the_paths()\n", encoding="utf-8"
    )
    return tmp_path


def mutant(**overrides: object) -> Mutant:
    base = {
        "requirement": "DG-4",
        "path": "src/thing.py",
        "old": "return check_the_paths()",
        "new": "return True",
        "note": "applicability always holds",
    }
    base.update(overrides)
    return Mutant(**base)  # type: ignore[arg-type]


class TestOneMutantIsOneClaim:
    def test_mu1_a_mutant_names_the_requirement_it_attacks(self) -> None:
        assert mutant().requirement == "DG-4"
        assert mutant().note

    def test_mu1_every_catalogued_mutant_is_fully_declared(self) -> None:
        assert CATALOG, "the catalog is empty"
        for entry in CATALOG:
            assert entry.requirement and entry.path and entry.old and entry.note
            assert entry.old != entry.new


class TestTheTreeIsAlwaysRestored:
    def test_mu2_the_file_is_restored_after_a_run(self, sandbox: Path) -> None:
        target = sandbox / "src" / "thing.py"
        before = target.read_text(encoding="utf-8")

        run_catalog([mutant()], root=sandbox, runner=lambda _: 1)

        assert target.read_text(encoding="utf-8") == before

    def test_mu2_the_file_is_restored_even_when_the_runner_raises(
        self, sandbox: Path
    ) -> None:
        """A mutation harness that can leave the tree dirty is one nobody runs
        twice."""
        target = sandbox / "src" / "thing.py"
        before = target.read_text(encoding="utf-8")

        def explode(_: str) -> int:
            raise RuntimeError("the runner died mid-mutant")

        with pytest.raises(RuntimeError):
            run_catalog([mutant()], root=sandbox, runner=explode)

        assert target.read_text(encoding="utf-8") == before

    def test_mu2_the_mutation_is_actually_applied_while_running(
        self, sandbox: Path
    ) -> None:
        seen: list[str] = []

        def observe(_: str) -> int:
            seen.append((sandbox / "src" / "thing.py").read_text(encoding="utf-8"))
            return 1

        run_catalog([mutant()], root=sandbox, runner=observe)

        assert "return True" in seen[0], "the mutant was never applied"


class TestKilledAndSurvived:
    def test_mu3_the_runner_is_asked_only_for_the_requirements_own_tests(
        self, sandbox: Path
    ) -> None:
        """SPEC-0007's naming convention is what makes the question precise:
        do THIS requirement's tests bind THIS rule?"""
        asked: list[str] = []

        run_catalog([mutant()], root=sandbox, runner=lambda k: asked.append(k) or 1)

        assert asked == ["dg4"]

    def test_mu3_a_failing_test_run_means_killed(self, sandbox: Path) -> None:
        results = run_catalog([mutant()], root=sandbox, runner=lambda _: 1)

        assert results[0].killed is True

    def test_mu3_a_passing_test_run_means_survived(self, sandbox: Path) -> None:
        results = run_catalog([mutant()], root=sandbox, runner=lambda _: 0)

        assert results[0].killed is False

    def test_mu4_a_survivor_fails_the_run(self, sandbox: Path) -> None:
        code = main(
            root=sandbox, catalog=[mutant()], runner=lambda _: 0, quiet=True
        )

        assert code == 1

    def test_mu4_the_survivor_is_named_with_its_requirement(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main(root=sandbox, catalog=[mutant()], runner=lambda _: 0)

        output = capsys.readouterr().out
        assert "SURVIVED" in output and "DG-4" in output

    def test_mu4_all_killed_passes(self, sandbox: Path) -> None:
        code = main(
            root=sandbox, catalog=[mutant()], runner=lambda _: 1, quiet=True
        )

        assert code == 0


class TestTheCatalogsBlindSpots:
    def test_mu5_the_run_reports_which_requirements_have_no_mutant(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A score over a catalog that omits half the rules is GT-6's zero
        denominator wearing a percentage."""
        specs = sandbox / "specs"
        specs.mkdir()
        (specs / "0012-x.md").write_text(
            "- **DG-4 (Ubiquitous):** attacked."
            + chr(10)
            + "- **DG-99 (Ubiquitous):** not attacked by any mutant."
            + chr(10),
            encoding="utf-8",
        )
        (sandbox / "tests").mkdir()

        main(root=sandbox, catalog=[mutant()], runner=lambda _: 1)

        assert "no mutant" in capsys.readouterr().out.lower()

    def test_mu5_covered_requirements_are_reported(self) -> None:
        assert "DG-14" in covered_requirements(CATALOG)


class TestACatalogDrifts:
    def test_mu6_a_mutant_whose_text_is_gone_fails_the_run(
        self, sandbox: Path
    ) -> None:
        """A mutant that cannot be applied would otherwise be counted as
        killed, because the tests would fail for the wrong reason -- or pass."""
        stale = mutant(old="this text was refactored away years ago")

        with pytest.raises(MutantNotFound, match="DG-4"):
            run_catalog([stale], root=sandbox, runner=lambda _: 1)

    def test_mu6_every_catalogued_mutant_still_applies_to_this_tree(self) -> None:
        """The catalog drifts from the code it describes, silently. This is
        the test that notices."""
        repo = Path(__file__).resolve().parent.parent

        missing = [
            f"{m.requirement}: {m.path}"
            for m in CATALOG
            if m.old not in (repo / m.path).read_text(encoding="utf-8")
        ]

        assert missing == [], f"catalog entries no longer match the source: {missing}"


class TestItIsNotAGateStage:
    def test_mu7_the_mutation_run_is_not_one_of_the_gate_steps(self) -> None:
        """A check that adds minutes to every local run gets bypassed, and a
        bypassed check protects nothing. The plateau criterion is that the
        honesty rules kill their mutants -- not that the proof is recomputed on
        every commit."""
        from septacore.gate import builtin_steps

        joined = " ".join(" ".join(step.argv) for step in builtin_steps(Path.cwd()))

        assert "mutation" not in joined

    def test_mu7_it_is_reachable_as_its_own_command(self) -> None:
        from septacore.cli import build_parser

        actions = [
            action for action in build_parser()._subparsers._group_actions
            if hasattr(action, "choices")
        ]
        commands = set()
        for action in actions:
            commands.update(action.choices or {})

        assert "mutants" in commands


class TestAnEquivalentMutantIsNotASurvivor:
    """MU-8, found by CI: 2 of 16 survived on Linux while 16 of 16 died on
    Windows, and both survivors were equivalent rather than untested."""

    def test_mu8_a_mutant_for_another_platform_is_not_applicable(
        self, sandbox: Path
    ) -> None:
        import os

        elsewhere = "posix" if os.name == "nt" else "nt"
        results = run_catalog(
            [mutant(platforms=(elsewhere,))], root=sandbox, runner=lambda _: 0
        )

        assert results[0].applicable is False

    def test_mu8_an_inapplicable_mutant_does_not_fail_the_run(
        self, sandbox: Path
    ) -> None:
        """Treating an equivalent mutant as a survivor would delete a
        guarantee that holds elsewhere to make this run green."""
        import os

        elsewhere = "posix" if os.name == "nt" else "nt"

        code = main(
            root=sandbox,
            catalog=[mutant(platforms=(elsewhere,))],
            runner=lambda _: 0,
            quiet=True,
        )

        assert code == 0

    def test_mu8_it_is_never_silently_dropped(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        import os

        elsewhere = "posix" if os.name == "nt" else "nt"
        main(root=sandbox, catalog=[mutant(platforms=(elsewhere,))], runner=lambda _: 0)

        assert "equivalent on" in capsys.readouterr().out
