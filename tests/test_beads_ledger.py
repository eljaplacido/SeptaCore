"""Executable form of SPEC-0001 (specs/0001-beads-ledger.md).

Each test names the EARS requirement it encodes (BL-1 .. BL-7).
Bead: septa-4.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from septacore.beads import Bead, BeadsLedger

FIXTURE_ISSUES = [
    {"id": "septa-1", "type": "task", "priority": 2, "status": "closed",
     "title": "done work", "deps": [], "provenance": "bootstrap", "created": "2026-08-11"},
    {"id": "septa-2", "type": "task", "priority": 2, "status": "ready",
     "title": "dep satisfied", "deps": ["septa-1"], "provenance": "bootstrap",
     "created": "2026-08-11"},
    {"id": "septa-3", "type": "bug", "priority": 0, "status": "ready",
     "title": "critical, no deps", "deps": [], "provenance": "bootstrap", "created": "2026-08-11"},
    {"id": "septa-4", "type": "feature", "priority": 1, "status": "ready",
     "title": "blocked by open dep", "deps": ["septa-2"], "provenance": "septa-2",
     "created": "2026-08-11"},
    {"id": "septa-5", "type": "chore", "priority": 3, "status": "in_progress",
     "title": "already claimed", "deps": [], "provenance": "bootstrap", "created": "2026-08-11"},
]


@pytest.fixture()
def ledger(tmp_path: Path) -> BeadsLedger:
    path = tmp_path / "issues.jsonl"
    path.write_text(
        "\n".join(json.dumps(i) for i in FIXTURE_ISSUES) + "\n", encoding="utf-8"
    )
    return BeadsLedger(path=path)


def reload_raw(ledger: BeadsLedger) -> list[dict]:
    lines = ledger.path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestLoad:
    def test_bl1_parses_one_typed_bead_per_line(self, ledger: BeadsLedger) -> None:
        beads = ledger.load()
        assert len(beads) == 5
        assert all(isinstance(b, Bead) for b in beads)
        assert beads[1].deps == ("septa-1",), "deps must be a typed tuple"

    def test_get_returns_bead_or_raises(self, ledger: BeadsLedger) -> None:
        assert ledger.get("septa-3").title == "critical, no deps"
        with pytest.raises(KeyError):
            ledger.get("septa-999")


class TestReady:
    def test_bl2_bl3_dependency_aware_and_priority_ordered(
        self, ledger: BeadsLedger
    ) -> None:
        ready_ids = [b.id for b in ledger.ready()]
        # septa-4 is status=ready but its dep septa-2 is not closed (BL-3);
        # septa-5 is in_progress; septa-1 is closed. Priority orders the rest (BL-2).
        assert ready_ids == ["septa-3", "septa-2"]


class TestCreate:
    def test_bl4_appends_with_auto_id_and_provenance(self, ledger: BeadsLedger) -> None:
        bead = ledger.create(
            type="task",
            title="discovered refactor",
            provenance="septa-4",
            created="2026-08-11",
        )
        assert bead.id == "septa-6", "id must be sequential after the max existing"
        assert bead.status == "ready"
        assert bead.provenance == "septa-4"
        # Persisted: reload from disk and find it, still valid one-object-per-line JSONL.
        raw = reload_raw(ledger)
        assert raw[-1]["id"] == "septa-6"
        assert len(raw) == 6

    def test_bl7_unknown_dep_rejected_file_unmodified(self, ledger: BeadsLedger) -> None:
        before = ledger.path.read_text(encoding="utf-8")
        with pytest.raises(ValueError, match="septa-999"):
            ledger.create(
                type="task",
                title="dangling dep",
                provenance="septa-4",
                deps=("septa-999",),
            )
        assert ledger.path.read_text(encoding="utf-8") == before

    def test_invalid_type_rejected(self, ledger: BeadsLedger) -> None:
        with pytest.raises(ValueError, match="type"):
            ledger.create(type="saga", title="nope", provenance="septa-4")


class TestSetStatus:
    def test_bl5_transition_persists_and_preserves_others(
        self, ledger: BeadsLedger
    ) -> None:
        updated = ledger.set_status("septa-2", "in_progress")
        assert updated.status == "in_progress"
        raw = reload_raw(ledger)
        assert len(raw) == 5
        by_id = {r["id"]: r for r in raw}
        assert by_id["septa-2"]["status"] == "in_progress"
        assert by_id["septa-3"]["title"] == "critical, no deps", "others preserved"

    def test_bl6_unknown_bead_or_invalid_status_rejected(
        self, ledger: BeadsLedger
    ) -> None:
        before = ledger.path.read_text(encoding="utf-8")
        with pytest.raises(KeyError):
            ledger.set_status("septa-999", "closed")
        with pytest.raises(ValueError, match="status"):
            ledger.set_status("septa-2", "abandoned")
        assert ledger.path.read_text(encoding="utf-8") == before
