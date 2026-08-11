"""Executable form of SPEC-0002 (specs/0002-core-memory.md).

Each test names the EARS requirement it encodes.
Beads: septa-5 (CM-1..CM-6), septa-25 (CM-7).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from septacore.memory import (
    MANIFEST_CAPS,
    CoreMemory,
    CoreMemoryOverflowError,
    main,
)


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    (tmp_path / "MEMORY.md").write_text(
        "SeptaCore is a seven-plane harness. TDD Iron Rail is law.",
        encoding="utf-8",
    )
    (tmp_path / "USER.md").write_text(
        "Operator uses Windows + PowerShell. Prefers concise reports.",
        encoding="utf-8",
    )
    return tmp_path


class TestManifests:
    def test_cm1_caps_are_the_constitutional_constants(self) -> None:
        assert MANIFEST_CAPS == {"MEMORY.md": 4000, "USER.md": 2000}

    def test_cm2_render_contains_content_under_source_headers(self, root: Path) -> None:
        block = CoreMemory(root=root).render()
        assert "MEMORY.md" in block
        assert "TDD Iron Rail is law." in block
        assert "USER.md" in block
        assert "Prefers concise reports." in block

    def test_cm3_missing_manifest_is_omitted_without_error(self, root: Path) -> None:
        (root / "USER.md").unlink()
        memory = CoreMemory(root=root)
        assert set(memory.manifests()) == {"MEMORY.md"}
        block = memory.render()
        assert "TDD Iron Rail is law." in block
        assert "USER.md" not in block

    def test_cm3_no_manifests_renders_empty(self, tmp_path: Path) -> None:
        memory = CoreMemory(root=tmp_path)
        assert memory.manifests() == {}
        assert memory.render() == ""
        assert memory.validate() == []


class TestBounds:
    def test_cm4_oversized_manifest_reported_and_render_refused(
        self, root: Path
    ) -> None:
        (root / "USER.md").write_text("x" * 2001, encoding="utf-8")
        memory = CoreMemory(root=root)
        violations = memory.validate()
        assert len(violations) == 1
        assert "USER.md" in violations[0]
        assert "2001" in violations[0]
        assert "2000" in violations[0]
        with pytest.raises(CoreMemoryOverflowError):
            memory.render()

    def test_cm4_at_cap_is_valid(self, root: Path) -> None:
        (root / "USER.md").write_text("x" * 2000, encoding="utf-8")
        assert CoreMemory(root=root).validate() == []

    def test_cm4_cap_measures_raw_file_text_not_stripped_content(
        self, root: Path
    ) -> None:
        """The cap bounds what is injected, and whitespace is injected too.

        Measuring `len(content.strip())` would let a file sit over its cap
        while validate() reported nothing -- the exact mutation that survived
        the probe. Stripped length is under the cap here; raw length is not.
        """
        padded = "x" * 1995 + "\n" * 10
        assert len(padded.strip()) < 2000 < len(padded)
        (root / "USER.md").write_text(padded, encoding="utf-8")
        violations = CoreMemory(root=root).validate()
        assert len(violations) == 1
        assert "USER.md" in violations[0]

    def test_cm2_sections_are_separated_not_concatenated(self, root: Path) -> None:
        """Without a separator the second manifest's header is glued to the
        end of the first section and stops being a header at all."""
        block = CoreMemory(root=root).render()
        assert "\n\n## Core memory (USER.md)" in block

    def test_cm2_section_bodies_are_normalized(self, root: Path) -> None:
        """Manifest content is stripped before injection, so incidental
        trailing newlines do not become prompt content."""
        (root / "USER.md").write_text("\n\n  padded body  \n\n", encoding="utf-8")
        block = CoreMemory(root=root).render()
        assert "## Core memory (USER.md)\n\npadded body" in block
        assert not block.endswith("\n")


class TestGateEntryPoint:
    def test_cm5_main_green_within_caps(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(root)
        assert main([]) == 0

    def test_cm5_main_red_on_violation(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (root / "MEMORY.md").write_text("x" * 4001, encoding="utf-8")
        monkeypatch.chdir(root)
        assert main([]) != 0

    def test_cm5_main_red_on_user_manifest_violation(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The USER.md limb of the cap check, which no test exercised."""
        (root / "USER.md").write_text("x" * 2001, encoding="utf-8")
        monkeypatch.chdir(root)
        assert main([]) != 0


class TestManifestFloor:
    """CM-7: an absent anchor must be as loud as an oversized one."""

    def test_cm7_missing_lists_absent_manifests(self, root: Path) -> None:
        assert CoreMemory(root=root).missing() == []
        (root / "USER.md").unlink()
        assert CoreMemory(root=root).missing() == ["USER.md"]
        (root / "MEMORY.md").unlink()
        assert CoreMemory(root=root).missing() == ["MEMORY.md", "USER.md"]

    def test_cm7_main_red_when_a_manifest_is_missing(
        self, root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (root / "USER.md").unlink()
        monkeypatch.chdir(root)
        assert main([]) != 0
        assert "USER.md" in capsys.readouterr().out

    def test_cm7_main_red_on_an_empty_repository_root(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The measured hole: no manifests at all used to report GREEN."""
        monkeypatch.chdir(tmp_path)
        assert main([]) != 0
