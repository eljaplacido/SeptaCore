"""TR-8/TR-9 and BL-9: the stages must see everything and crash on nothing.

Bead: septa-110, septa-81. Kept in its own module rather than appended to
tests/test_traceability.py, because the fixture here writes a deliberately
undecodable file and that byte sequence has no business living in a source
file other tools also read.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.traceability import Traceability, UndecodableFile
from septacore.traceability import main as traceability_main

# Bytes that are not valid UTF-8, built rather than written literally so this
# module stays plain ASCII.
NOT_UTF8 = bytes([0xFF, 0xFE, 0x00]) + b" def test_x(): pass"


def declare(root: Path) -> None:
    """A root with one requirement and an empty tests/ directory."""
    (root / "specs").mkdir()
    (root / "specs" / "0001-x.md").write_text(
        "- **XX-1 (Ubiquitous):** a thing.", encoding="utf-8"
    )
    (root / "tests").mkdir()


class TestSpecDiscovery:
    def test_tr8_specifications_are_discovered_recursively(
        self, tmp_path: Path
    ) -> None:
        """The repository map already recurses over specs/, so the two
        disagreed about what a specification is -- and a project that groups
        its specifications in subdirectories was reported as having none."""
        nested = tmp_path / "specs" / "domain" / "billing"
        nested.mkdir(parents=True)
        (nested / "0001-x.md").write_text(
            "- **XX-1 (Ubiquitous):** a thing.", encoding="utf-8"
        )
        (tmp_path / "tests").mkdir()

        assert "XX-1" in Traceability(root=tmp_path).requirements()


class TestUndecodableFiles:
    def test_tr9_a_file_that_cannot_be_decoded_fails_by_name(
        self, tmp_path: Path
    ) -> None:
        """TR-7 anticipated a file that does not PARSE and left the file that
        does not DECODE, which raised UnicodeDecodeError out of the stage."""
        declare(tmp_path)
        (tmp_path / "tests" / "test_binary.py").write_bytes(NOT_UTF8)

        with pytest.raises(UndecodableFile, match="test_binary.py"):
            Traceability(root=tmp_path).referenced()

    def test_tr9_the_gate_reports_it_rather_than_crashing(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        declare(tmp_path)
        (tmp_path / "tests" / "test_binary.py").write_bytes(NOT_UTF8)

        assert traceability_main(["--root", str(tmp_path)]) == 1
        assert "test_binary.py" in capsys.readouterr().out


class TestTheLedgerIsAbsentNotBroken:
    """BL-9, bead septa-81."""

    def test_bl9_a_missing_ledger_is_reported_not_raised(
        self, tmp_path: Path
    ) -> None:
        """A repository that has not adopted the ledger is a normal state.
        `read_text` on a path that does not exist is a traceback."""
        from septacore.beads import BeadsLedger, LedgerNotFound

        ledger = BeadsLedger(path=tmp_path / ".beads" / "issues.jsonl")

        with pytest.raises(LedgerNotFound, match="issues.jsonl"):
            ledger.load()

    def test_bl9_the_command_names_the_remedy(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from septacore.cli import main as cli_main

        (tmp_path / ".septacore.json").write_text("{}", encoding="utf-8")

        assert cli_main(["ready", "--repo", str(tmp_path)]) == 2
        output = capsys.readouterr().out
        assert "septacore init" in output
        assert "NOT MEASURED" in output


class TestTheGuardIsReachable:
    """TR-9's placement, bead septa-127.

    The handler sat below the call that raises: main() counted requirements
    before entering the try, so the first read of specs/ bypassed it entirely.
    """

    def test_tr9_an_undecodable_spec_is_reported_not_raised(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (tmp_path / "specs").mkdir()
        (tmp_path / "tests").mkdir()
        (tmp_path / "specs" / "0001-x.md").write_bytes(
            b"- **AA-1 (Ubiquitous):** caf\xe9 au lait."
        )

        assert traceability_main(["--root", str(tmp_path)]) == 1
        assert "0001-x.md" in capsys.readouterr().out
