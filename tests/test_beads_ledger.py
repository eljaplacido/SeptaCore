"""Executable form of SPEC-0001 (specs/0001-beads-ledger.md).

Each test names the EARS requirement it encodes (BL-1 .. BL-7).
Bead: septa-4.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from septacore.beads import Bead, BeadsLedger, resolve_prefix

REPO_ROOT = Path(__file__).resolve().parents[1]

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


    def test_bl3_a_dep_that_is_neither_ready_nor_closed_still_blocks(
        self, ledger: BeadsLedger
    ) -> None:
        """BL-3 says a dep blocks until it is *closed*, not until it leaves
        'ready'. Every fixture dep was ready or closed, so a gate testing
        `!= "ready"` was indistinguishable from one testing `== "closed"` --
        and `in_progress`/`blocked` deps are the states BL-3 exists for.
        """
        blocked = ledger.create(
            type="task",
            title="waits on claimed work",
            provenance="septa-5",
            deps=("septa-5",),  # septa-5 is in_progress, not closed
        )
        assert blocked.id not in [b.id for b in ledger.ready()]

    def test_bl6_blocked_is_a_legal_status(self, ledger: BeadsLedger) -> None:
        """The status vocabulary is part of the contract; narrowing it
        silently rejects a transition the spec permits."""
        assert ledger.set_status("septa-2", "blocked").status == "blocked"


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

    def test_bl4_empty_provenance_rejected_file_unmodified(
        self, ledger: BeadsLedger
    ) -> None:
        """Article IV's provenance mandate had no test at all: deleting the
        guard outright changed nothing, so work could be appended with no
        link to the task that discovered it."""
        before = ledger.path.read_text(encoding="utf-8")
        with pytest.raises(ValueError, match="provenance"):
            ledger.create(type="task", title="orphan", provenance="")
        assert ledger.path.read_text(encoding="utf-8") == before

    def test_bl4_id_is_max_plus_one_not_count_plus_one(self, tmp_path: Path) -> None:
        """The canonical id-allocation defect. The shared fixture runs 1..5
        with no gaps, where count-based and max-based allocation agree; a
        deleted or reserved id makes them diverge and collide."""
        path = tmp_path / "gapped.jsonl"
        gapped = [
            {"id": "septa-1", "type": "task", "priority": 2, "status": "closed",
             "title": "first", "deps": [], "provenance": "bootstrap",
             "created": "2026-08-11"},
            {"id": "septa-7", "type": "task", "priority": 2, "status": "ready",
             "title": "seventh", "deps": [], "provenance": "bootstrap",
             "created": "2026-08-11"},
        ]
        path.write_text(
            "\n".join(json.dumps(i) for i in gapped) + "\n", encoding="utf-8"
        )
        ledger = BeadsLedger(path=path)
        assert ledger.create(type="task", title="next", provenance="septa-7").id == (
            "septa-8"
        )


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
        # BL-1/BL-5: the round-trip must be lossless, field for field. Asserting
        # one field let to_record() silently drop 'created', which would erase
        # the creation date of every pre-existing bead on the next rewrite.
        assert by_id["septa-3"] == FIXTURE_ISSUES[2], "untouched records byte-identical"
        assert by_id["septa-2"] == {**FIXTURE_ISSUES[1], "status": "in_progress"}

    def test_bl6_unknown_bead_or_invalid_status_rejected(
        self, ledger: BeadsLedger
    ) -> None:
        before = ledger.path.read_text(encoding="utf-8")
        with pytest.raises(KeyError):
            ledger.set_status("septa-999", "closed")
        with pytest.raises(ValueError, match="status"):
            ledger.set_status("septa-2", "abandoned")
        assert ledger.path.read_text(encoding="utf-8") == before


class TestConcurrentWrites:
    """BL-10, bead septa-127.

    Six concurrent `septacore create` calls produced four beads, two of them
    allocated septa-4, one lost with exit 0. Article IV makes create the only
    sanctioned write path, so an agent fleet logging discovered work loses some
    of it and nothing says so.
    """

    def test_bl10_concurrent_creates_do_not_lose_beads(self, tmp_path: Path) -> None:
        import concurrent.futures

        from septacore.beads import BeadsLedger

        path = tmp_path / ".beads" / "issues.jsonl"
        path.parent.mkdir()
        path.write_text("", encoding="utf-8")

        def add(n: int) -> None:
            BeadsLedger(path=path).create(
                type="task", title=f"concurrent {n}", provenance="bl-10"
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(add, range(8)))

        beads = BeadsLedger(path=path).load()
        assert len(beads) == 8, f"beads were lost: {[b.id for b in beads]}"
        assert len({b.id for b in beads}) == 8, "two beads share an id"

    def test_bl11_a_held_lock_is_waited_for_whatever_errno_the_platform_uses(
        self, tmp_path: Path
    ) -> None:
        """BL-11: contention refused as EACCES must be waited out, not aborted.

        Windows refuses `O_CREAT | O_EXCL` on a lock file in the delete-pending
        window with `PermissionError`, not `FileExistsError`. The acquire loop
        caught only the latter, so a writer that arrived ten milliseconds early
        abandoned its bead instead of waiting -- 8 of 300 eight-way concurrent
        trials lost one. This forces the platform's other signal to occur on
        every run, so the requirement is verified on POSIX too.
        """
        import os as os_module

        from septacore.beads import BeadsLedger

        path = tmp_path / ".beads" / "issues.jsonl"
        path.parent.mkdir()
        path.write_text("", encoding="utf-8")
        lock = path.with_name(f"{path.name}.lock")

        real_open = os_module.open
        refusals = {"remaining": 3}

        def refuse_the_lock_a_few_times(file, flags, *args, **kwargs):  # type: ignore[no-untyped-def]
            if str(file) == str(lock) and refusals["remaining"] > 0:
                refusals["remaining"] -= 1
                raise PermissionError(13, "Permission denied", str(file))
            return real_open(file, flags, *args, **kwargs)

        import unittest.mock

        with unittest.mock.patch.object(os_module, "open", refuse_the_lock_a_few_times):
            bead = BeadsLedger(path=path).create(
                type="task", title="waited for the lock", provenance="bl-11"
            )

        assert refusals["remaining"] == 0, "the refusal never happened; the test proved nothing"
        beads = BeadsLedger(path=path).load()
        assert [b.id for b in beads] == [bead.id], "the write was abandoned, not retried"

    def test_bl11_a_refusal_that_outlives_the_timeout_is_reported_as_busy(
        self, tmp_path: Path
    ) -> None:
        """BL-11: waiting must not become swallowing.

        A lock location that is genuinely unwritable is not contention, and the
        fix for the delete-pending window must not turn it into an infinite
        wait or a silent success. It ends as `LedgerBusy` with the refusal
        attached, inside the declared timeout.
        """
        import os as os_module

        from septacore.beads import BeadsLedger, LedgerBusy

        path = tmp_path / ".beads" / "issues.jsonl"
        path.parent.mkdir()
        path.write_text("", encoding="utf-8")
        lock = path.with_name(f"{path.name}.lock")

        real_open = os_module.open

        def always_refuse(file, flags, *args, **kwargs):  # type: ignore[no-untyped-def]
            if str(file) == str(lock):
                raise PermissionError(13, "Permission denied", str(file))
            return real_open(file, flags, *args, **kwargs)

        import unittest.mock

        with unittest.mock.patch("septacore.beads.LOCK_TIMEOUT", 0.05):
            with unittest.mock.patch.object(os_module, "open", always_refuse):
                with pytest.raises(LedgerBusy) as caught:
                    BeadsLedger(path=path).create(
                        type="task", title="never acquires", provenance="bl-11"
                    )

        assert isinstance(caught.value.__cause__, PermissionError), (
            "the refusal that caused the wait must be attached, not discarded"
        )
        assert path.read_text(encoding="utf-8") == "", "the ledger was written without the lock"

    def test_bl10_a_write_is_atomic(self, tmp_path: Path) -> None:
        """A process killed mid-write must leave the previous ledger intact,
        not a truncated one. The write goes to a temporary file and is replaced
        in one step, so no reader ever sees a half-written ledger."""
        from septacore.beads import BeadsLedger

        path = tmp_path / ".beads" / "issues.jsonl"
        path.parent.mkdir()
        path.write_text("", encoding="utf-8")
        ledger = BeadsLedger(path=path)
        ledger.create(type="task", title="first", provenance="bl-10")
        before = path.read_text(encoding="utf-8")

        import unittest.mock

        with unittest.mock.patch("os.replace", side_effect=OSError("killed")):
            with pytest.raises(OSError):
                ledger.create(type="task", title="second", provenance="bl-10")

        assert path.read_text(encoding="utf-8") == before, "the ledger was damaged"


class TestIdUniquenessAcrossRefs:
    """BL-12/BL-13: an id is unique across every ref, not just the checkout.

    Provenance: septa-155/septa-163. Five collisions in one session, each
    recovered by copying one branch's ledger onto another, which is why every
    pull request that session had to be stacked.

    These build real git repositories. A fabricated ref list would prove the
    scanner works rather than that the allocator consults it, which is the
    distinction ADR-0009's P-6 section was written about.
    """

    @staticmethod
    def _repo(root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        for args in (("init", "-q", "-b", "master"),
                     ("config", "user.email", "t@example.invalid"),
                     ("config", "user.name", "T"),
                     ("config", "commit.gpgsign", "false")):
            subprocess.run(["git", "-C", str(root), *args], check=True,
                           capture_output=True)

    @staticmethod
    def _commit(root: Path, message: str) -> None:
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message],
                       check=True, capture_output=True)

    def _ledger(self, root: Path) -> BeadsLedger:
        path = root / ".beads" / "issues.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text("", encoding="utf-8")
        return BeadsLedger(path=path)

    def test_bl12_allocation_skips_an_id_taken_on_another_branch(
        self, tmp_path: Path
    ) -> None:
        """The exact failure: two branches from one commit, same id."""
        root = tmp_path / "repo"
        self._repo(root)
        ledger = self._ledger(root)
        ledger.create(type="task", title="one", provenance="p")  # -1
        self._commit(root, "base")

        # Branch A takes -2 and is committed away from the working tree.
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "-b", "a"],
                       check=True, capture_output=True)
        taken = ledger.create(type="task", title="branch a", provenance="p")
        self._commit(root, "a")
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "master"],
                       check=True, capture_output=True)

        # Branch B, cut from the same commit, must NOT reuse it.
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "-b", "b"],
                       check=True, capture_output=True)
        minted = ledger.create(type="task", title="branch b", provenance="p")
        assert minted.id != taken.id, (
            f"both branches minted {minted.id}; the allocator read only the "
            "working tree"
        )

    def test_bl12_a_tag_also_reserves_an_id(self, tmp_path: Path) -> None:
        root = tmp_path / "repo"
        self._repo(root)
        ledger = self._ledger(root)
        ledger.create(type="task", title="one", provenance="p")
        self._commit(root, "base")
        reserved = ledger.create(type="task", title="tagged", provenance="p")
        self._commit(root, "tagged")
        subprocess.run(["git", "-C", str(root), "tag", "v1"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", str(root), "reset", "-q", "--hard", "HEAD~1"],
                       check=True, capture_output=True)
        minted = ledger.create(type="task", title="after reset", provenance="p")
        assert minted.id != reserved.id, "a tag is a ref and reserves its ids"

    def test_bl12_outside_a_repository_it_still_allocates(
        self, tmp_path: Path
    ) -> None:
        """A tree with no git is not an error; there are simply no other refs."""
        ledger = self._ledger(tmp_path / "plain")
        first = ledger.create(type="task", title="one", provenance="p")
        second = ledger.create(type="task", title="two", provenance="p")
        assert first.id != second.id

    def test_bl13_a_duplicate_id_raises_rather_than_picking_one(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / ".beads" / "issues.jsonl"
        path.parent.mkdir(parents=True)
        row = ('{"id": "septa-1", "type": "task", "title": "t", "status": '
               '"ready", "priority": 2, "provenance": "p", "deps": []}')
        path.write_text(row + "\n" + row + "\n", encoding="utf-8")
        with pytest.raises(Exception) as excinfo:
            BeadsLedger(path=path).load()
        assert "septa-1" in str(excinfo.value)

    def test_bl13_the_duplicate_guard_does_not_fire_on_a_clean_ledger(
        self, tmp_path: Path
    ) -> None:
        ledger = self._ledger(tmp_path / "clean")
        ledger.create(type="task", title="one", provenance="p")
        ledger.create(type="task", title="two", provenance="p")
        assert len(ledger.load()) == 2


class TestContextualPrefix:
    """BL-14/BL-15: an id names the project it belongs to.

    Beads: septa-121, septa-164. Every governed project's work items were
    called `septa-N` -- somebody else's identity on your backlog.
    """

    @staticmethod
    def _seed(root: Path, rows: str = "") -> Path:
        path = root / ".beads" / "issues.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rows, encoding="utf-8")
        return path

    @staticmethod
    def _row(bead_id: str) -> str:
        return json.dumps({
            "id": bead_id, "type": "task", "title": "t", "status": "ready",
            "priority": 2, "provenance": "p", "deps": [],
        }) + "\n"

    def test_bl14_a_declaration_wins(self, tmp_path: Path) -> None:
        (tmp_path / ".septacore.json").write_text(
            json.dumps({"ledger": {"prefix": "climatenews"}}), encoding="utf-8"
        )
        path = self._seed(tmp_path)
        assert resolve_prefix(tmp_path, path) == "climatenews"

    def test_bl14_the_ledgers_own_history_beats_derivation(
        self, tmp_path: Path
    ) -> None:
        """Order two: a rename must not fork the identity of recorded work."""
        path = self._seed(tmp_path, self._row("acme-1") + self._row("acme-2"))
        assert resolve_prefix(tmp_path, path) == "acme"

    def test_bl14_an_empty_ledger_derives_from_the_directory(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "My Project"
        root.mkdir()
        path = self._seed(root)
        assert resolve_prefix(root, path) == "my-project"

    def test_bl14_derivation_sanitises(self, tmp_path: Path) -> None:
        root = tmp_path / "Weird_Name.v2!"
        root.mkdir()
        path = self._seed(root)
        prefix = resolve_prefix(root, path)
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", prefix), prefix

    def test_bl14_a_new_ledger_mints_under_the_derived_prefix(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "widgets"
        root.mkdir()
        path = self._seed(root)
        bead = BeadsLedger(path=path, id_prefix=resolve_prefix(root, path)).create(
            type="task", title="first", provenance="p"
        )
        assert bead.id == "widgets-1", bead.id

    def test_bl14_this_repository_keeps_septa(self, tmp_path: Path) -> None:
        """The rule must not renumber 164 existing beads. Order two holds."""
        assert resolve_prefix(REPO_ROOT, REPO_ROOT / ".beads" / "issues.jsonl") == "septa"

    def test_bl15_two_prefixes_in_one_ledger_raise(self, tmp_path: Path) -> None:
        path = self._seed(tmp_path, self._row("acme-1") + self._row("other-1"))
        with pytest.raises(Exception) as excinfo:
            resolve_prefix(tmp_path, path)
        assert "acme" in str(excinfo.value) and "other" in str(excinfo.value)

    def test_bl15_the_guard_does_not_fire_on_one_prefix(self, tmp_path: Path) -> None:
        path = self._seed(tmp_path, self._row("acme-1") + self._row("acme-9"))
        assert resolve_prefix(tmp_path, path) == "acme"

    def test_bl14_the_cli_actually_uses_the_resolved_prefix(
        self, tmp_path: Path
    ) -> None:
        """The rule must be wired, not merely available. septa-140 recorded
        what a requirement certified by a function nobody calls is worth."""
        from septacore.beads import ledger_for

        root = tmp_path / "widgets"
        root.mkdir()
        self._seed(root)
        assert ledger_for(root).id_prefix == "widgets"
