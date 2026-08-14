"""Executable form of SPEC-0015 (specs/0015-published-figures.md).

Each test names the EARS requirement it encodes (FG-1 .. FG-14).
Beads: septa-143, septa-149.

The skeleton fixture copies the parts of this repository the producers read,
so a test can move the tree underneath a published figure and watch the stage
go RED -- which is the whole contract, and cannot be exercised against a tree
the test is forbidden to modify.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from septacore.figures import (
    FIGURES_MD,
    READINGS,
    REGENERATE_COMMAND,
    Figures,
    HistoryUnavailable,
    ProducerError,
    ReadingsError,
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


def _git(cwd: Path, *args: str) -> str:
    """Run git in `cwd`, failing the test loudly rather than silently."""
    done = subprocess.run(
        ("git", *args), cwd=cwd, capture_output=True, text=True, check=True
    )
    return done.stdout


@pytest.fixture()
def committed(skeleton: Path) -> Path:
    """A skeleton whose readings ledger has a committed past to compare against.

    FG-13 needs a prior state. The spec chose Git history over an in-file hash
    chain, so the fixture is a real repository rather than a stub -- a mechanism
    tested against a fake of its own evidence store proves nothing about it.
    """
    _git(skeleton, "init", "-q", "-b", "main")
    _git(skeleton, "config", "user.email", "gate@septacore.invalid")
    _git(skeleton, "config", "user.name", "the gate")
    _git(skeleton, "config", "commit.gpgsign", "false")
    _git(skeleton, "add", "-A")
    _git(skeleton, "commit", "-q", "-m", "the readings as they were recorded")
    return skeleton


def _rows(ledger: Path) -> list[str]:
    return [
        line
        for line in ledger.read_text(encoding="utf-8").splitlines()
        if line.startswith("{")
    ]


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
        self, committed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """THE contract. FIGURES.md is correct; the tree then moves underneath
        one published figure, and the stage must go RED naming the fix.

        This is failure 1 (README said 142 while the gate printed 148) in the
        smallest form that reproduces it.

        It asserts a GREEN gate, so it takes `committed` rather than `skeleton`:
        since FG-13 a ledger with no readable past is amber, and this test is
        about FG-3. The assertions are unchanged.
        """
        skeleton = committed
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

    def test_fg3_write_makes_it_green_again(self, committed: Path) -> None:
        """`committed` for the same reason: it asserts GREEN, and FG-13 is
        amber on a tree whose ledger has no readable past."""
        skeleton = committed
        agents = skeleton / "AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8") + "\n## Article XI — Invented\n",
            encoding="utf-8",
        )
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert main(["--write", "--root", str(skeleton)]) == 0
        assert main(["--check", "--root", str(skeleton)]) == 0


class TestReadingsAreNotFigures:
    def test_fg5_the_ledger_holds_dated_readings_with_named_sources(
        self, figures: Figures
    ) -> None:
        readings = figures.readings()
        assert readings, f"{READINGS} records no readings"
        for reading in readings:
            assert reading.date and reading.source and reading.unit
            assert reading.subject and reading.quantity

    def test_fg5_no_reading_is_also_a_figure_key(self, figures: Figures) -> None:
        """A quantity that cannot be recomputed must not be published as one
        that can. That confusion is failures 2, 3, 4 and 5."""
        keys = {figure.key for figure in figures.figures()}
        for reading in figures.readings():
            assert f"{reading.subject}.{reading.quantity}" not in keys

    def test_fg6_two_values_for_one_reading_are_red(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Failure 3: climatenews overhead published as 461 ms and as 199 ms
        inside one document, with nothing marking which run either came from."""
        row = {
            "subject": "climatenews", "quantity": "gate-overhead",
            "value": 461, "unit": "ms", "date": "2026-08-13",
            "source": "one run, cited once",
        }
        contradiction = dict(row, value=199)
        ledger = skeleton / READINGS
        with ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
            handle.write(json.dumps(contradiction) + "\n")

        with pytest.raises(ReadingsError, match="461"):
            Figures(root=skeleton).readings()
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert "199" in capsys.readouterr().out

    def test_fg7_an_undated_reading_is_red(self, skeleton: Path) -> None:
        """An undated reading is a present-tense claim, which is failure 4."""
        row = {
            "subject": "council", "quantity": "gate-overhead",
            "value": 166, "unit": "ms", "source": "ADR-0009",
        }
        (skeleton / READINGS).open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        with pytest.raises(ReadingsError, match="date"):
            Figures(root=skeleton).readings()

    @pytest.mark.parametrize("missing", ["subject", "quantity", "value", "unit", "source"])
    def test_fg7_a_reading_missing_any_field_is_red(
        self, skeleton: Path, missing: str
    ) -> None:
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 166,
            "unit": "ms", "date": "2026-08-13", "source": "ADR-0009",
        }
        del row[missing]
        (skeleton / READINGS).open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        with pytest.raises(ReadingsError, match=missing):
            Figures(root=skeleton).readings()

    def test_fg7_a_malformed_date_is_red(self, skeleton: Path) -> None:
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 166,
            "unit": "ms", "date": "13 August", "source": "ADR-0009",
        }
        (skeleton / READINGS).open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        with pytest.raises(ReadingsError, match="YYYY-MM-DD"):
            Figures(root=skeleton).readings()

    def test_fg8_how_many_times_something_was_measured_is_itself_a_figure(
        self, figures: Figures
    ) -> None:
        """Failure 7: the README said each foreign project had been measured
        `twice` while ADR-0009 printed three readings for council. A count
        spelled as an English word is still a figure."""
        rows = {figure.key: value for figure, value in figures.rows()}
        counts = {k: v for k, v in rows.items() if k.endswith(".readings")}
        assert counts, "no reading-count figure is published"
        for key, value in counts.items():
            assert isinstance(value, int) and value >= 1, key
        assert rows["council.gate-overhead.readings"] == 3


class TestCitations:
    def test_fg9_this_repository_cites_no_figure_it_does_not_define(
        self, figures: Figures
    ) -> None:
        assert figures.dangling_citations() == []

    def test_fg9_a_citation_of_an_undefined_key_is_red(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """specs/0014 cites an 87% share the README does not contain -- a
        cross-reference to a figure that was deleted."""
        (skeleton / "specs" / "0099-invented.md").write_text(
            "# SPEC-0099: Invented\n\nThe gate reports [figure: no.such.key].\n",
            encoding="utf-8",
        )
        dangling = Figures(root=skeleton).dangling_citations()
        assert any("no.such.key" in d for d in dangling)
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert "0099-invented.md" in capsys.readouterr().out

    def test_fg9_a_citation_of_an_unrecorded_reading_is_red(
        self, skeleton: Path
    ) -> None:
        (skeleton / "specs" / "0099-invented.md").write_text(
            "# SPEC-0099: Invented\n\nSee [reading: council/gate-overhead@1999-01-01].\n",
            encoding="utf-8",
        )
        dangling = Figures(root=skeleton).dangling_citations()
        assert any("1999-01-01" in d for d in dangling)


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


class TestTheLedgerIsAppendOnly:
    """FG-13. The rule was prose in two files, encoded nowhere, and this series
    broke it twice with the gate GREEN throughout."""

    def test_fg13_this_repository_has_lost_no_reading(self, figures: Figures) -> None:
        assert figures.vanished_readings() == []

    def test_fg13_a_row_deleted_after_it_was_committed_is_red(
        self, committed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """`septacore/beads-total` and `septacore/beads-closed` were removed
        from this file outright, and five requirements passed over the gap."""
        ledger = committed / READINGS
        text = ledger.read_text(encoding="utf-8")
        victim = _rows(ledger)[-1]
        ledger.write_text(text.replace(victim + "\n", ""), encoding="utf-8")
        # Keep FG-3 satisfied so that FG-13 is unambiguously what fails.
        Figures(root=committed).write()

        gone = Figures(root=committed).vanished_readings()
        assert len(gone) == 1, gone
        assert json.loads(victim)["quantity"] in gone[0]

        assert main(["--check", "--root", str(committed)]) == 1
        assert "RED" in capsys.readouterr().out

    def test_fg13_a_row_edited_in_place_is_red(
        self, committed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The defect exactly: a rebase changed one recorded value and rewrote
        its source. FG-6 saw no contradiction because nothing was added."""
        ledger = committed / READINGS
        original = _rows(ledger)[-1]
        edited = json.dumps(dict(json.loads(original), value="edited to agree"))
        ledger.write_text(
            ledger.read_text(encoding="utf-8").replace(original, edited),
            encoding="utf-8",
        )
        Figures(root=committed).write()

        gone = Figures(root=committed).vanished_readings()
        assert len(gone) == 1, gone
        assert main(["--check", "--root", str(committed)]) == 1
        assert "RED" in capsys.readouterr().out

    def test_fg13_appending_a_row_is_green(self, committed: Path) -> None:
        """The file must still be writable in the one direction it allows."""
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 512,
            "unit": "ms", "date": "2026-08-15", "source": "a later run, appended",
        }
        with (committed / READINGS).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        Figures(root=committed).write()

        assert Figures(root=committed).vanished_readings() == []
        assert main(["--check", "--root", str(committed)]) == 0

    def test_fg13_a_ledger_with_no_history_could_not_measure(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Defeat mode 3. A stage that cannot see the evidence has not found
        the evidence sound, so it reports amber and never GREEN (GT-6)."""
        with pytest.raises(HistoryUnavailable):
            Figures(root=skeleton).vanished_readings()
        assert main(["--check", "--root", str(skeleton)]) == 2
        assert "could not measure" in capsys.readouterr().out.lower()

    def test_fg13_a_shallow_clone_could_not_measure(
        self, committed: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Defeat mode 2, and the reason CI sets `fetch-depth: 0`. With only
        HEAD fetched the check compares the file to itself, which is a zero
        denominator wearing a GREEN."""
        head = _git(committed, "rev-parse", "HEAD").strip()
        (committed / ".git" / "shallow").write_text(head + "\n", encoding="utf-8")

        with pytest.raises(HistoryUnavailable, match="shallow"):
            Figures(root=committed).vanished_readings()
        assert main(["--check", "--root", str(committed)]) == 2
        assert "could not measure" in capsys.readouterr().out.lower()

    def test_fg13_could_not_measure_never_masks_a_red(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Amber must not be reachable while a blocking check is failing, or
        deleting the repository becomes a way to hide a stale manifest."""
        agents = skeleton / "AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8") + "\n## Article XI — Invented\n",
            encoding="utf-8",
        )
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert REGENERATE_COMMAND in capsys.readouterr().out


class TestSupersession:
    """FG-14. Nothing is deleted, so a row is retired by a later row that says
    which rows it retires and why."""

    def test_fg14_a_citation_matching_several_live_rows_is_red(
        self, skeleton: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """`council` carries three overhead readings taken on one day and
        ADR-0009 names which run each came from. Citing the day alone promises
        one value and delivers three -- failure 3, in a new place."""
        (skeleton / "specs" / "0099-invented.md").write_text(
            "# SPEC-0099\n\nOverhead was [reading: council/gate-overhead@2026-08-13].\n",
            encoding="utf-8",
        )
        dangling = Figures(root=skeleton).dangling_citations()
        assert any("council/gate-overhead@2026-08-13" in d for d in dangling), dangling
        assert main(["--check", "--root", str(skeleton)]) == 1
        assert "0099-invented.md" in capsys.readouterr().out

    def test_fg14_a_superseding_row_makes_that_citation_resolve(
        self, committed: Path
    ) -> None:
        """`committed`, not `skeleton`: this asserts a GREEN gate, and a tree
        with no history is amber under FG-13 however sound its citations are."""
        skeleton = committed
        (skeleton / "specs" / "0099-invented.md").write_text(
            "# SPEC-0099\n\nOverhead was [reading: council/gate-overhead@2026-08-13].\n",
            encoding="utf-8",
        )
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 211,
            "unit": "ms", "date": "2026-08-13",
            "source": "ADR-0009 re-verification, re-recorded with its run named",
            "supersedes": {
                "date": "2026-08-13",
                "why": "three runs of one day were cited as though they were one",
            },
        }
        with (skeleton / READINGS).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        Figures(root=skeleton).write()

        assert Figures(root=skeleton).dangling_citations() == []
        assert main(["--check", "--root", str(skeleton)]) == 0

    def test_fg14_multiplicity_nothing_cites_is_legal(self, figures: Figures) -> None:
        """The ledger keys identity on the source deliberately, so that three
        runs of one day can coexist. Only a citation of them is a claim."""
        days = [r for r in figures.readings() if r.identity[:2] == ("council", "gate-overhead")]
        assert len(days) >= 3
        assert figures.dangling_citations() == []

    def test_fg14_a_superseded_row_is_still_rendered(self, figures: Figures) -> None:
        """Withdrawal is an append, not a deletion: the retired row stays
        visible and FG-8 still counts it."""
        superseded = figures.superseded_readings()
        assert superseded, "this repository records no supersession"
        rendered = figures.render()
        for reading in superseded:
            assert str(reading.value) in rendered

    def test_fg14_a_supersession_with_no_reason_is_red(self, skeleton: Path) -> None:
        """A withdrawal that states no reason is the deletion FG-13 forbids,
        wearing a field."""
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 211,
            "unit": "ms", "date": "2026-08-13", "source": "a re-recording",
            "supersedes": {"date": "2026-08-13"},
        }
        (skeleton / READINGS).open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        with pytest.raises(ReadingsError, match="why"):
            Figures(root=skeleton).readings()

    def test_fg14_a_supersession_with_no_date_is_red(self, skeleton: Path) -> None:
        """Naming the date stops a supersession silently swallowing a reading
        of the same quantity taken on another day and appended later."""
        row = {
            "subject": "council", "quantity": "gate-overhead", "value": 211,
            "unit": "ms", "date": "2026-08-13", "source": "a re-recording",
            "supersedes": {"why": "no date named"},
        }
        (skeleton / READINGS).open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        with pytest.raises(ReadingsError, match="date"):
            Figures(root=skeleton).readings()
