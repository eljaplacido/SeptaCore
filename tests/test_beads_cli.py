"""Executable form of SPEC-0004 (specs/0004-beads-cli.md).

Each test names the EARS requirement it encodes (BC-1 .. BC-8).
Bead: septa-9. Plan authored by TriageAgent.plan_task.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from septacore.beads import default_ledger_path, main

FIXTURE_ISSUES = [
    {"id": "septa-1", "type": "task", "priority": 2, "status": "closed",
     "title": "done work", "deps": [], "provenance": "bootstrap", "created": "2026-08-11"},
    {"id": "septa-2", "type": "bug", "priority": 0, "status": "ready",
     "title": "critical thing", "deps": [], "provenance": "bootstrap", "created": "2026-08-11"},
    {"id": "septa-3", "type": "task", "priority": 1, "status": "ready",
     "title": "blocked thing", "deps": ["septa-2"], "provenance": "bootstrap",
     "created": "2026-08-11"},
]


@pytest.fixture()
def ledger(tmp_path: Path) -> Path:
    path = tmp_path / "issues.jsonl"
    path.write_text(
        "\n".join(json.dumps(i) for i in FIXTURE_ISSUES) + "\n", encoding="utf-8"
    )
    return path


def run(ledger: Path, *args: str) -> int:
    return main(["--ledger", str(ledger), *args])


class TestQueries:
    def test_bc2_ready_is_dependency_aware_and_priority_ordered(
        self, ledger: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(ledger, "ready") == 0
        out = capsys.readouterr().out
        assert "septa-2" in out
        assert "septa-3" not in out, "dep septa-2 is not closed (BL-3)"
        assert "septa-1" not in out, "closed beads are not ready"

    def test_bc3_list_shows_every_bead_with_status_and_priority(
        self, ledger: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(ledger, "list") == 0
        out = capsys.readouterr().out
        for bead_id in ("septa-1", "septa-2", "septa-3"):
            assert bead_id in out
        assert "closed" in out
        assert "critical thing" in out


class TestMutations:
    def test_bc4_create_appends_and_prints_assigned_id(
        self, ledger: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = run(
            ledger, "create", "--type", "task", "--title", "new work",
            "--provenance", "septa-2", "--priority", "1",
        )
        assert code == 0
        assert "septa-4" in capsys.readouterr().out
        records = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x]
        assert records[-1]["title"] == "new work"
        assert records[-1]["provenance"] == "septa-2"

    def test_bc5_close_transitions_and_reports(
        self, ledger: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(ledger, "close", "septa-2") == 0
        assert "closed" in capsys.readouterr().out
        records = {
            json.loads(x)["id"]: json.loads(x)
            for x in ledger.read_text(encoding="utf-8").splitlines() if x
        }
        assert records["septa-2"]["status"] == "closed"
        assert records["septa-1"]["title"] == "done work", "others preserved"


class TestFailureModes:
    def test_bc6_unknown_bead_exits_nonzero_leaving_ledger_untouched(
        self, ledger: Path
    ) -> None:
        before = ledger.read_text(encoding="utf-8")
        assert run(ledger, "close", "septa-999") != 0
        assert ledger.read_text(encoding="utf-8") == before

    def test_bc6_invalid_type_exits_nonzero_leaving_ledger_untouched(
        self, ledger: Path
    ) -> None:
        before = ledger.read_text(encoding="utf-8")
        code = run(
            ledger, "create", "--type", "saga", "--title", "nope",
            "--provenance", "septa-2",
        )
        assert code != 0
        assert ledger.read_text(encoding="utf-8") == before

    def test_bc8_no_subcommand_exits_nonzero(self, ledger: Path) -> None:
        assert run(ledger) != 0


class TestModuleWiring:
    def test_bc7_default_ledger_points_at_the_repository_ledger(self) -> None:
        assert default_ledger_path().name == "issues.jsonl"
        assert default_ledger_path().parent.name == ".beads"

    def test_bc1_module_is_runnable_with_dash_m(self) -> None:
        """`python -m septacore.beads` must work without a package."""
        result = subprocess.run(
            [sys.executable, "-m", "septacore.beads", "--help"],
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0
        for sub in ("list", "ready", "create", "close"):
            assert sub in result.stdout
