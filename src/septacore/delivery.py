"""Delivery sensor — the gate's only reader of flow rather than state (SPEC-0016).

Every other stage measures a property of the tree as it stands. This one asks
whether the work is *moving*: how far the checkout has diverged from its trunk,
how old the oldest unmerged commit is, and whether the change spans so many
specifications that no reviewer can hold it (DL-1, DL-2).

It is **advisory and must stay advisory** (DL-3). A stage whose RED verdict is
cleared only by the merge it is blocking is a stage that gets deleted.

Nothing here writes. Reading git is the whole of its authority, and a tree it
cannot read is *not applicable*, never a failure (DL-4).

Gate entry point::

    python -m septacore.delivery
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# DL-1: the trunk names a project's own convention, so it is read, not guessed.
# These are only the fallback order when nothing is declared.
CANDIDATE_TRUNKS: tuple[str, ...] = ("master", "main", "trunk")

#: DL-2: `specs/0014-blueprint-validation.md` -> `0014-blueprint-validation`.
SPEC_PATH = re.compile(r"^specs/(?P<stem>[0-9]{4}-[^/]+)\.md$")

#: DL-2: the `- **Beads:** septa-147, septa-148` line a specification carries.
BEADS_LINE = re.compile(r"^-\s*\*\*Beads:\*\*\s*(?P<ids>.+)$", re.MULTILINE)
BEAD_ID = re.compile(r"[a-z]+-\d+")

# PS-11 / DG-15 taught this twice: resolve and launch the same thing, and never
# let a subprocess failure escape a stage that is contractually unable to fail.
_GIT_TIMEOUT = 30.0


class _Unusable:
    """Sentinel: a declaration exists and cannot be used (DG-2)."""

    __slots__ = ()

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return "UNUSABLE"


UNUSABLE = _Unusable()


@dataclass(frozen=True)
class Divergence:
    """What separates this checkout from its trunk."""

    trunk: str
    commits_ahead: int
    files_changed: int
    oldest_days: int
    specs: tuple[str, ...] = ()
    entangled: bool = False


@dataclass
class DeliveryStage:
    """Reads delivery state from git. Never writes, never raises (DL-4)."""

    root: Path

    def _git(self, *args: str) -> str | None:
        """Run one git command, or return None if it cannot be run at all."""
        try:
            result = subprocess.run(
                ["git", "-C", str(self.root), *args],
                capture_output=True, text=True, timeout=_GIT_TIMEOUT,
            )
        except (OSError, subprocess.SubprocessError):
            # DL-4: git missing, root absent, .git unreadable, or a hang.
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    def declared_trunk(self) -> str | None | _Unusable:
        """The trunk a declaration names.

        Three outcomes, and keeping them apart is the whole point (DG-2):
        ``None`` means no declaration exists and a fallback is legitimate;
        ``UNUSABLE`` means one exists and cannot be read, which is a refusal
        rather than an absence; a string is the declared trunk.

        DG-14's rule reaches here. Falling back to `master` because somebody's
        JSON has a typo reports a confident divergence against a branch that
        nobody named, which is a guess that partly fits.
        """
        declaration = self.root / ".septacore.json"
        if not declaration.is_file():
            return None
        try:
            payload = json.loads(declaration.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return UNUSABLE
        if not isinstance(payload, dict):
            return UNUSABLE
        delivery = payload.get("delivery")
        if delivery is None:
            # A valid declaration that simply does not govern delivery. Most
            # projects declare steps and nothing else; that is not an error.
            return None
        if not isinstance(delivery, dict):
            return UNUSABLE
        trunk = delivery.get("trunk")
        if trunk is None:
            return None
        if not isinstance(trunk, str) or not trunk:
            return UNUSABLE
        return trunk

    def resolve_trunk(self) -> str | None:
        """DL-1: declared, then the remote head, then a conventional name.

        Returns None rather than picking one, because a guessed trunk produces a
        confident divergence figure about somebody else's repository (P-5).
        """
        declared = self.declared_trunk()
        if declared is UNUSABLE:
            # DG-2: a declaration that exists and cannot be used is an
            # error; DL-4 renders that error as not-applicable, not a raise.
            return None
        if isinstance(declared, str):
            # A declared trunk that does not exist is a refusal, not a fallback:
            # silently measuring against a different branch than the one named
            # is exactly the class of confident falsehood DG-14 was written for.
            return declared if self._rev(declared) else None

        head = self._git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
        if head:
            name = head.rsplit("/", 1)[-1]
            if self._rev(f"origin/{name}"):
                return f"origin/{name}"

        for name in CANDIDATE_TRUNKS:
            if self._rev(name):
                return name
        return None

    def _rev(self, ref: str) -> str | None:
        return self._git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")

    def divergence(self) -> Divergence | None:
        """Everything the stage reports, or None when it cannot measure (DL-4)."""
        if self._git("rev-parse", "--git-dir") is None:
            return None
        if self._rev("HEAD") is None:
            # DL-4: an initialised repository with no commits has no divergence.
            return None
        trunk = self.resolve_trunk()
        if trunk is None:
            return None

        span = f"{trunk}..HEAD"
        revs = self._git("rev-list", span)
        if revs is None:
            # DL-4: unreachable trunk, e.g. a shallow clone without it.
            return None
        commits = [line for line in revs.splitlines() if line.strip()]

        if not commits:
            # DL-1: on the trunk is a measured zero, never an absence (GT-6).
            return Divergence(trunk=trunk, commits_ahead=0, files_changed=0,
                              oldest_days=0)

        paths = self._changed_paths(span)
        specs = self._specifications(paths)
        return Divergence(
            trunk=trunk,
            commits_ahead=len(commits),
            files_changed=len(paths),
            oldest_days=self._oldest_days(span),
            specs=specs,
            entangled=self._is_entangled(specs),
        )

    def _changed_paths(self, span: str) -> tuple[str, ...]:
        changed = self._git("diff", "--name-only", span)
        if not changed:
            return ()
        return tuple(sorted({line for line in changed.splitlines() if line.strip()}))

    def _oldest_days(self, span: str) -> int:
        """DL-1: the age of the OLDEST unmerged commit, which is the one that
        has been waiting. The newest is always young and says nothing."""
        stamps = self._git("log", "--format=%ct", span)
        if not stamps:
            return 0
        try:
            oldest = min(int(line) for line in stamps.splitlines() if line.strip())
        except ValueError:
            return 0
        now = datetime.now(timezone.utc).timestamp()
        return max(0, int((now - oldest) // 86400))

    @staticmethod
    def _specifications(paths: tuple[str, ...]) -> tuple[str, ...]:
        stems = {m.group("stem") for p in paths if (m := SPEC_PATH.match(p))}
        return tuple(sorted(stems))

    def _is_entangled(self, specs: tuple[str, ...]) -> bool:
        """DL-2: several specifications with no bead common to all of them.

        The shared bead is what makes a broad change one piece of work. Without
        it, breadth is just several changes wearing one commit.
        """
        if len(specs) < 2:
            return False
        common: set[str] | None = None
        for stem in specs:
            beads = self._beads_of(self.root / "specs" / f"{stem}.md")
            common = beads if common is None else (common & beads)
            if not common:
                return True
        return not common

    @staticmethod
    def _beads_of(path: Path) -> set[str]:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # A specification changed and then deleted still names a path.
            return set()
        match = BEADS_LINE.search(text)
        if match is None:
            return set()
        return set(BEAD_ID.findall(match.group("ids")))


def report_lines(divergence: Divergence | None) -> list[str]:
    """The stage's whole output, so a test can read it without a subprocess."""
    if divergence is None:
        return ["[delivery] NOT APPLICABLE - no readable trunk to diverge from"]

    if divergence.commits_ahead == 0:
        return [f"[delivery] GREEN - level with {divergence.trunk}"]

    head = (
        f"[delivery] {divergence.commits_ahead} commit(s) ahead of "
        f"{divergence.trunk}, {divergence.files_changed} file(s), "
        f"oldest {divergence.oldest_days}d"
    )
    if not divergence.entangled:
        return [head]

    return [
        head,
        "  ENTANGLED - this change spans specifications with no bead in common:",
        *[f"    specs/{stem}.md" for stem in divergence.specs],
        "  Article VII: split it now, while splitting is still one command.",
    ]


def main(argv: list[str] | None = None) -> int:
    """DL-3: this returns 0 or 2, never 1. It cannot fail the gate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    stage = DeliveryStage(root=Path(args.root).resolve())
    divergence = stage.divergence()
    for line in report_lines(divergence):
        print(line)
    # DG-4/DG-7: nothing to measure is the could-not-measure state, and a
    # divergence -- however bad -- is a report, not a failing verdict.
    return 0 if divergence is not None else 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
