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


class TestModuleLevelSkipIsNotVerification:
    """TR-11. A module that cannot be imported without skipping verifies nothing.

    Measured 2026-08-18 (septa-139): a two-requirement probe tree in which pytest
    reported `2 skipped` while the same tree's traceability stage reported
    `GREEN - 2/2 requirements verified`.
    """

    def test_tr11_module_level_skip_disqualifies_every_test_in_the_file(
        self, sandbox: Path
    ) -> None:
        write_test(sandbox, (
            "import pytest\n\n"
            'pytest.skip("not yet", allow_module_level=True)\n\n\n'
            "def test_xx1_named_but_never_imported() -> None:\n"
            "    assert True\n"
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr11_the_keyword_is_not_what_makes_it_module_level(
        self, sandbox: Path
    ) -> None:
        """Position decides, not the keyword. A bare module-scope skip call also
        aborts the import, and pytest merely errors instead of skipping."""
        write_test(sandbox, (
            "import pytest\n\n"
            'pytest.skip("not yet")\n\n\n'
            "def test_xx1_named_but_never_imported() -> None:\n"
            "    assert True\n"
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr11_a_skip_inside_a_function_is_not_module_level(
        self, sandbox: Path
    ) -> None:
        """The guard must not over-refuse: a module defining a helper that skips
        still executes, and its OTHER tests remain verification (septa-142)."""
        write_test(sandbox, (
            "import pytest\n\n\n"
            "def _helper() -> None:\n"
            '    pytest.skip("only if called")\n\n\n'
            "def test_xx1_runs_and_asserts() -> None:\n"
            "    assert True\n"
        ))
        assert Traceability(root=sandbox).unreferenced() == {}

    def test_tr11_a_module_level_skip_still_fails_the_stage(
        self, sandbox: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_test(sandbox, (
            "import pytest\n\n"
            'pytest.skip("not yet", allow_module_level=True)\n\n\n'
            "def test_xx1_named_but_never_imported() -> None:\n"
            "    assert True\n"
        ))
        assert main(["--root", str(sandbox)]) == 1
        assert "XX-1" in capsys.readouterr().out


class TestRenamedSkipIsStillASkip:
    """TR-12. The binding disqualifies the test, not the spelling."""

    def test_tr12_a_renamed_import_of_skip_is_caught(self, sandbox: Path) -> None:
        write_test(sandbox, (
            "from pytest import skip as bail\n\n\n"
            "def test_xx1_named_but_skipped() -> None:\n"
            '    bail("not yet")\n'
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr12_an_unrenamed_from_import_is_still_caught(
        self, sandbox: Path
    ) -> None:
        """The spelling route must keep working: TR-12 is a union, never a swap."""
        write_test(sandbox, (
            "from pytest import skip\n\n\n"
            "def test_xx1_named_but_skipped() -> None:\n"
            '    skip("not yet")\n'
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr12_an_aliased_module_import_is_caught(self, sandbox: Path) -> None:
        write_test(sandbox, (
            "import pytest as pt\n\n\n"
            "def test_xx1_named_but_skipped() -> None:\n"
            '    pt.skip("not yet")\n'
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()

    def test_tr12_a_local_name_that_is_not_pytests_skip_still_counts(
        self, sandbox: Path
    ) -> None:
        """Resolution must not become the only rule. A call named `skip` that
        pytest never bound is still refused, because TR-12 keeps the spelling
        match; this pins the union so a later refactor cannot quietly drop it."""
        write_test(sandbox, (
            "def skip(_reason: str) -> None:\n"
            "    return None\n\n\n"
            "def test_xx1_named_but_skipped() -> None:\n"
            '    skip("not yet")\n'
        ))
        assert "XX-1" in Traceability(root=sandbox).unreferenced()
