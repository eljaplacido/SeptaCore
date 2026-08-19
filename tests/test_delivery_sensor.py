"""Executable form of SPEC-0016 (specs/0016-delivery-sensor.md).

Each test names the EARS requirement it encodes (DL-1 .. DL-4).
Beads: septa-154, septa-155.

Every fixture builds a real git repository in ``tmp_path``. ADR-0009's P-6
section is the reason: a test that constructs the world it is testing cannot
notice which property of that world costs anything, and DG-23 was closed by an
assertion against a fabricated tree it never came near failing on. A delivery
sensor tested against a hand-built ``Divergence`` would certify a reader that
never reads git, which is the same defect one layer out.
"""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from septacore.delivery import DeliveryStage, Divergence, main

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def _init(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q", "-b", "master")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "commit.gpgsign", "false")


def _commit(root: Path, name: str, body: str, *, days_ago: int = 0) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    _git(root, "add", "-A")
    # Age is the quantity under test, so it is stamped RELATIVE to now. An
    # absolute date here would assert a different age every day it was run --
    # a figure with no producer, which is the defect SPEC-0015 exists for.
    when = datetime.now(timezone.utc) - timedelta(days=days_ago)
    stamp = when.isoformat()
    env = dict(os.environ)
    env["GIT_AUTHOR_DATE"] = stamp
    env["GIT_COMMITTER_DATE"] = stamp
    subprocess.run(
        ["git", "-C", str(root), "commit", "-q", "-m", f"add {name}"],
        check=True, capture_output=True, text=True, env=env,
    )


@pytest.fixture()
def trunk_only(tmp_path: Path) -> Path:
    """A repository sitting exactly on its trunk: nothing diverges."""
    root = tmp_path / "trunk_only"
    _init(root)
    _commit(root, "README.md", "# fixture\n")
    return root


@pytest.fixture()
def diverged(tmp_path: Path) -> Path:
    """Two commits ahead of master, the older of them three days old."""
    root = tmp_path / "diverged"
    _init(root)
    _commit(root, "README.md", "# fixture\n")
    _git(root, "checkout", "-q", "-b", "feat/septa-1-thing")
    _commit(root, "specs/0001-a.md", "- **AA-1 (Ubiquitous):** a\n", days_ago=3)
    _commit(root, "tests/test_a.py", "def test_aa1_a() -> None:\n    assert True\n",
            days_ago=1)
    return root


@pytest.fixture()
def entangled(tmp_path: Path) -> Path:
    """One branch touching requirements from three unrelated specifications."""
    root = tmp_path / "entangled"
    _init(root)
    _commit(root, "README.md", "# fixture\n")
    _git(root, "checkout", "-q", "-b", "wip/everything")
    _commit(root, "specs/0001-a.md", "- **AA-1 (Ubiquitous):** a\n", days_ago=4)
    _commit(root, "specs/0002-b.md", "- **BB-1 (Ubiquitous):** b\n", days_ago=4)
    _commit(root, "specs/0003-c.md", "- **CC-1 (Ubiquitous):** c\n", days_ago=4)
    return root


class TestDivergence:
    """DL-1: commits ahead, files changed, age of the oldest unmerged commit."""

    def test_dl1_reports_commits_files_and_age(self, diverged: Path) -> None:
        divergence = DeliveryStage(root=diverged).divergence()
        assert isinstance(divergence, Divergence)
        assert divergence.commits_ahead == 2
        assert divergence.files_changed == 2
        assert divergence.oldest_days == 3, "age is the OLDEST commit, not the newest"

    def test_dl1_on_the_trunk_is_a_measured_zero(self, trunk_only: Path) -> None:
        """Sitting on trunk is a measured zero, never `not applicable` (GT-6)."""
        divergence = DeliveryStage(root=trunk_only).divergence()
        assert divergence is not None
        assert divergence.commits_ahead == 0
        assert divergence.files_changed == 0
        assert divergence.oldest_days == 0

    def test_dl1_trunk_is_declared_never_guessed(self, diverged: Path) -> None:
        declaration = '{"delivery": {"trunk": "feat/septa-1-thing"}}'
        (diverged / ".septacore.json").write_text(declaration, encoding="utf-8")
        divergence = DeliveryStage(root=diverged).divergence()
        assert divergence is not None
        assert divergence.commits_ahead == 0, "a declared trunk beats the default"


class TestEntanglement:
    """DL-2: breadth across specifications is the actionable signal."""

    def test_dl2_names_every_specification_the_change_spans(
        self, entangled: Path
    ) -> None:
        divergence = DeliveryStage(root=entangled).divergence()
        assert divergence is not None
        assert divergence.entangled is True
        assert divergence.specs == ("0001-a", "0002-b", "0003-c")

    def test_dl2_one_specification_is_not_entangled(self, diverged: Path) -> None:
        divergence = DeliveryStage(root=diverged).divergence()
        assert divergence is not None
        assert divergence.entangled is False
        assert divergence.specs == ("0001-a",)

    def test_dl2_a_change_touching_no_specification_is_not_entangled(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "prose"
        _init(root)
        _commit(root, "README.md", "# fixture\n")
        _git(root, "checkout", "-q", "-b", "docs/thing")
        _commit(root, "CONTRIBUTING.md", "hello\n")
        _commit(root, "GLOSSARY.md", "hello\n")
        divergence = DeliveryStage(root=root).divergence()
        assert divergence is not None
        assert divergence.commits_ahead == 2
        assert divergence.entangled is False, "prose breadth is not spec breadth"


class TestVerdict:
    """DL-3: advisory, and never the blocking step that deadlocks its own fix."""

    def test_dl3_the_builtin_step_is_advisory(self) -> None:
        from septacore.gate import builtin_steps

        steps = {step.name: step for step in builtin_steps(REPO_ROOT)}
        assert "delivery" in steps, "the sensor must be wired into the gate"
        assert steps["delivery"].kind == "advisory"

    def test_dl3_entanglement_never_returns_a_failing_exit_code(
        self, entangled: Path
    ) -> None:
        """The worst case the sensor can report must not be EXIT_FAILED."""
        assert main(["--root", str(entangled)]) != 1


class TestRefusal:
    """DL-4: unreadable is `not applicable`, never a crash and never a failure."""

    def test_dl4_a_tree_that_is_not_a_repository_is_not_applicable(
        self, tmp_path: Path
    ) -> None:
        plain = tmp_path / "plain"
        plain.mkdir()
        (plain / "a.txt").write_text("hi", encoding="utf-8")
        assert DeliveryStage(root=plain).divergence() is None
        assert main(["--root", str(plain)]) == 0

    def test_dl4_a_repository_with_no_commits_is_not_applicable(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "empty"
        _init(root)
        assert DeliveryStage(root=root).divergence() is None

    def test_dl4_an_unresolvable_trunk_refuses_rather_than_picking_one(
        self, diverged: Path
    ) -> None:
        declaration = '{"delivery": {"trunk": "no/such/branch"}}'
        (diverged / ".septacore.json").write_text(declaration, encoding="utf-8")
        assert DeliveryStage(root=diverged).divergence() is None

    def test_dl4_a_malformed_declaration_refuses_rather_than_raising(
        self, diverged: Path
    ) -> None:
        (diverged / ".septacore.json").write_text("{not json", encoding="utf-8")
        assert DeliveryStage(root=diverged).divergence() is None

    def test_dl4_never_raises_on_any_unreadable_tree(self, tmp_path: Path) -> None:
        """The refusal contract is the whole requirement: no path may raise."""
        broken = tmp_path / "broken"
        broken.mkdir()
        (broken / ".git").write_text("not a directory", encoding="utf-8")
        assert DeliveryStage(root=broken).divergence() is None
        assert DeliveryStage(root=tmp_path / "does-not-exist").divergence() is None
