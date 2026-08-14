"""TR-10: a requirement is verified only by a test that EXECUTES.

Bead: septa-135. Kept in its own module rather than appended to
tests/test_traceability.py, because every fixture here writes a test file whose
whole point is that it does not run, and pytest collects this directory.

The fixtures are written as source strings into a sandbox root, so the skipped
tests under test are never collected by the suite running them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.traceability import Traceability, main

SPEC_FIXTURE = """# SPEC-0099: Example

- **XX-1 (Ubiquitous):** the only test naming this one may or may not run.
"""


@pytest.fixture()
def sandbox(tmp_path: Path) -> Path:
    (tmp_path / "specs").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "specs" / "0099-example.md").write_text(SPEC_FIXTURE, encoding="utf-8")
    return tmp_path


def write_test(sandbox: Path, source: str) -> None:
    (sandbox / "tests" / "test_x.py").write_text(source, encoding="utf-8")


class TestASkippedTestIsNotVerification:
    """TR-10. The measured defect: the gate reported 172/172 verified while the
    same run reported 13 skipped, and eight of those requirements had no test
    other than the skip."""

    def test_tr10_a_skip_call_in_the_body_does_not_verify(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            "def test_xx1_does_the_thing():\n"
            '    pytest.skip("Phase 3 not yet reached")\n',
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr10_a_real_test_of_the_same_shape_still_verifies(
        self, sandbox: Path
    ) -> None:
        """The guard must not refuse everything: an executing test that names
        the requirement is still coverage."""
        write_test(
            sandbox,
            "import pytest\n\n"
            "def test_xx1_does_the_thing():\n"
            "    assert 1 == 1\n",
        )
        assert "XX-1" in Traceability(root=sandbox).referenced()

    def test_tr10_a_skip_mark_on_the_function_does_not_verify(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            '@pytest.mark.skip(reason="later")\n'
            "def test_xx1_does_the_thing():\n"
            "    assert True\n",
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr10_a_skipif_mark_on_the_function_does_not_verify(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            "@pytest.mark.skipif(True, reason=\"later\")\n"
            "def test_xx1_does_the_thing():\n"
            "    assert True\n",
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr10_a_skip_mark_on_the_enclosing_class_does_not_verify(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            '@pytest.mark.skip(reason="later")\n'
            "class TestGroup:\n"
            '    """Covers XX-1."""\n\n'
            "    def test_thing(self):\n"
            "        assert True\n",
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr10_a_module_pytestmark_skip_does_not_verify(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            "pytestmark = pytest.mark.skip(reason=\"later\")\n\n"
            "def test_xx1_does_the_thing():\n"
            "    assert True\n",
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr10_a_class_claim_survives_one_executing_method(
        self, sandbox: Path
    ) -> None:
        """A class docstring is a claim only while something under it runs."""
        write_test(
            sandbox,
            "import pytest\n\n"
            "class TestGroup:\n"
            '    """Covers XX-1."""\n\n'
            "    def test_skipped(self):\n"
            '        pytest.skip("later")\n\n'
            "    def test_real(self):\n"
            "        assert True\n",
        )
        assert "XX-1" in Traceability(root=sandbox).referenced()

    def test_tr10_a_class_claim_dies_when_every_method_skips(
        self, sandbox: Path
    ) -> None:
        write_test(
            sandbox,
            "import pytest\n\n"
            "class TestGroup:\n"
            '    """Covers XX-1."""\n\n'
            "    def test_one(self):\n"
            '        pytest.skip("later")\n\n'
            "    def test_two(self):\n"
            '        pytest.skip("later")\n',
        )
        assert "XX-1" in Traceability(root=sandbox).unreferenced()


class TestTheGateReportsIt:
    def test_tr10_the_gate_fails_and_names_the_orphan(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A skipped placeholder must not be able to turn the gate green."""
        write_test(
            sandbox,
            "import pytest\n\n"
            "def test_xx1_does_the_thing():\n"
            '    pytest.skip("Phase 3 not yet reached")\n',
        )
        assert main(["--root", str(sandbox)]) == 1
        output = capsys.readouterr().out
        assert "XX-1" in output
        assert "0/1" in output
