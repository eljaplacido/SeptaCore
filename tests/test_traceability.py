"""Executable form of SPEC-0007 (specs/0007-spec-test-traceability.md).

Each test names the EARS requirement it encodes (TR-1 .. TR-5).
Bead: septa-10.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.traceability import Traceability, main

REPO_ROOT = Path(__file__).resolve().parents[1]

SPEC_FIXTURE = """# SPEC-0099: Example

- **XX-1 (Ubiquitous):** covered by a test.
- **XX-2 (Unwanted):** nobody verifies this one.
- **XX-10 (Ubiquitous):** distinct from XX-1.

Prose mentioning YY-1 must not count as a declaration.
"""


@pytest.fixture()
def sandbox(tmp_path: Path) -> Path:
    (tmp_path / "specs").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "specs" / "0099-example.md").write_text(SPEC_FIXTURE, encoding="utf-8")
    return tmp_path


class TestExtraction:
    def test_tr1_declarations_are_extracted_from_specs(self, sandbox: Path) -> None:
        (sandbox / "tests" / "test_x.py").write_text("", encoding="utf-8")
        requirements = Traceability(root=sandbox).requirements()
        assert set(requirements) == {"XX-1", "XX-2", "XX-10"}
        assert requirements["XX-1"].name == "0099-example.md"

    def test_tr1_prose_mentions_are_not_declarations(self, sandbox: Path) -> None:
        assert "YY-1" not in Traceability(root=sandbox).requirements()

    def test_tr2_a_test_docstring_naming_the_id_counts(self, sandbox: Path) -> None:
        (sandbox / "tests" / "test_x.py").write_text(
            'def test_thing():\n    """Covers XX-1."""\n', encoding="utf-8"
        )
        assert "XX-1" in Traceability(root=sandbox).referenced()

    def test_tr2_an_enclosing_test_class_may_carry_the_claim(
        self, sandbox: Path
    ) -> None:
        (sandbox / "tests" / "test_x.py").write_text(
            'class TestGroup:\n'
            '    """Covers XX-1."""\n\n'
            '    def test_thing(self):\n'
            '        pass\n',
            encoding="utf-8",
        )
        assert "XX-1" in Traceability(root=sandbox).referenced()

    def test_tr6_a_module_docstring_range_does_not_claim_coverage(
        self, sandbox: Path
    ) -> None:
        """The measured defect: a requirement was reported verified with no
        test at all, because its identifier fell inside a prose range in a
        module docstring. The real identifier is deliberately not written
        here -- naming it in this docstring would claim coverage of it, which
        is the very confusion under test."""
        (sandbox / "tests" / "test_x.py").write_text(
            '"""Each test names the requirement it encodes (XX-1 .. XX-10)."""\n\n'
            "def test_unrelated():\n    pass\n",
            encoding="utf-8",
        )
        orphans = Traceability(root=sandbox).unreferenced()
        assert "XX-1" in orphans
        assert "XX-10" in orphans

    def test_tr6_fixture_data_does_not_claim_coverage(self, sandbox: Path) -> None:
        """A string literal is data, not a claim; a comment is a note, not one."""
        (sandbox / "tests" / "test_x.py").write_text(
            'FIXTURE = "- **XX-1 (Ubiquitous):** text"\n'
            "# XX-2 is handled elsewhere\n\n"
            "def test_unrelated():\n    pass\n",
            encoding="utf-8",
        )
        orphans = Traceability(root=sandbox).unreferenced()
        assert "XX-1" in orphans
        assert "XX-2" in orphans

    def test_tr7_an_unparseable_test_file_fails_the_gate(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (sandbox / "tests" / "test_broken.py").write_text(
            "def test_(:\n", encoding="utf-8"
        )
        assert main(["--root", str(sandbox)]) == 1
        assert "test_broken.py" in capsys.readouterr().out

    def test_tr2_conventional_test_name_form_counts_as_a_reference(
        self, sandbox: Path
    ) -> None:
        """`def test_xx1_...` is how this repository names requirements."""
        (sandbox / "tests" / "test_x.py").write_text(
            "def test_xx1_does_the_thing(): pass\n", encoding="utf-8"
        )
        assert "XX-1" in Traceability(root=sandbox).referenced()

    def test_tr5_identifiers_do_not_bleed_across_numbers(self, sandbox: Path) -> None:
        """XX-10 in a test must not silently satisfy XX-1."""
        (sandbox / "tests" / "test_x.py").write_text("def test_xx10(): pass  # XX-10\n")
        orphans = Traceability(root=sandbox).unreferenced()
        assert "XX-1" in orphans
        assert "XX-10" not in orphans

    def test_tr5_a_longer_word_does_not_satisfy_an_identifier(
        self, sandbox: Path
    ) -> None:
        (sandbox / "tests" / "test_x.py").write_text("prefixxx1 = 1\n", encoding="utf-8")
        assert "XX-1" in Traceability(root=sandbox).unreferenced()


class TestGate:
    def test_tr3_orphans_fail_the_gate_and_are_listed(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (sandbox / "tests" / "test_x.py").write_text(
            "def test_xx1(): pass\ndef test_xx10(): pass\n", encoding="utf-8"
        )
        assert main(["--root", str(sandbox)]) == 1
        output = capsys.readouterr().out
        assert "XX-2" in output
        assert "0099-example.md" in output

    def test_tr3_full_coverage_passes(self, sandbox: Path) -> None:
        (sandbox / "tests" / "test_x.py").write_text(
            "def test_xx1(): pass\ndef test_xx2(): pass\ndef test_xx10(): pass\n",
            encoding="utf-8",
        )
        assert main(["--root", str(sandbox)]) == 0

    def test_tr4_counts_are_reported(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (sandbox / "tests" / "test_x.py").write_text(
            "def test_xx1(): pass\ndef test_xx2(): pass\ndef test_xx10(): pass\n",
            encoding="utf-8",
        )
        main(["--root", str(sandbox)])
        assert "3/3" in capsys.readouterr().out

    def test_tr3_this_repository_has_full_traceability(self) -> None:
        """The gate applied to SeptaCore itself: no orphaned requirements."""
        orphans = Traceability(root=REPO_ROOT).unreferenced()
        assert orphans == {}, f"unverified requirements: {sorted(orphans)}"
