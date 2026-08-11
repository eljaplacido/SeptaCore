"""Executable form of SPEC-0002 (specs/0002-core-memory.md).

Each test names the EARS requirement it encodes (CM-1 .. CM-6).
Bead: septa-5.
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


class TestGateEntryPoint:
    def test_cm5_main_green_within_caps(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(root)
        assert main() == 0

    def test_cm5_main_red_on_violation(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (root / "MEMORY.md").write_text("x" * 4001, encoding="utf-8")
        monkeypatch.chdir(root)
        assert main() != 0
