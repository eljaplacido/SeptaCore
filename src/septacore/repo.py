"""Governed-repository resolution (SPEC-0011).

The harness must be able to govern a repository it does not live in. Every
tool therefore resolves its root through here, and never from ``__file__``:
installed into a virtualenv, ``__file__`` points at the virtualenv, and a
gate that runs there reports GREEN about a tree it never read.

Precedence (PO-1): explicit argument, then ``SEPTACORE_REPO``, then the Git
top level of the working directory, then the working directory.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

ENV_VAR = "SEPTACORE_REPO"

# PO-5: what makes a directory a repository this harness governs at all.
# PO-1: what makes a directory look like a project ROOT. Deliberately broad:
# resolution is about finding where a repository begins.
GOVERNED_MARKERS = ("AGENTS.md", "specs", ".beads", "scripts/check.py")

# PO-13: what proves THIS harness was installed here. Deliberately narrow --
# only artifacts SeptaCore itself writes. `AGENTS.md` is an emerging
# cross-vendor convention and `specs/` is a common directory name; both of the
# operator's target projects carried AGENTS.md for other harnesses and were
# treated as governed, which is how the built-in stages came to run against
# repositories that had never heard of SeptaCore.
INSTALLED_MARKERS = (".septacore.json", ".beads")


class UngovernedRepositoryError(RuntimeError):
    """The resolved root carries none of the harness's artifacts (PO-5)."""


def git_toplevel(start: Path) -> Path | None:
    """The Git working-tree root containing *start*, or None."""
    try:
        result = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,  # PS-14: never inherit a blocking stdin
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    top = result.stdout.strip()
    return Path(top).resolve() if top else None


def resolve_root(
    explicit: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
) -> Path:
    """PO-1: the repository this invocation governs.

    ``cwd`` and ``env`` are injectable so the precedence itself is testable
    without changing the process's directory or environment.
    """
    if explicit is not None:
        return Path(explicit).resolve()

    environment = os.environ if env is None else env
    from_env = environment.get(ENV_VAR)
    if from_env:
        return Path(from_env).resolve()

    here = (Path.cwd() if cwd is None else Path(cwd)).resolve()

    top = git_toplevel(here)

    # PO-11: a repository boundary is a boundary. Walk up for an artifact the
    # harness installed, but never above the Git working tree containing us.
    # Without this bound, a directory merely NAMED `specs/` in an unrelated
    # ancestor captured the resolution -- PO-6's guard below was never
    # reached, because this loop returned first.
    for candidate in (here, *here.parents):
        if is_governed(candidate):
            return candidate
        if top is not None and candidate == top:
            break

    # PO-6: the Git top level is accepted ONLY if it is itself governed. An
    # enclosing unrelated repository is common -- on the machine this was
    # written, C:\Users is a Git working tree, so an unconditional fallback
    # would have taken the entire home directory as the governed repository.
    if top is not None and is_governed(top):
        return top
    return here


def is_governed(root: Path) -> bool:
    """True when *root* carries any artifact this harness installs."""
    return any((root / marker).exists() for marker in GOVERNED_MARKERS)


def missing_markers(root: Path) -> list[str]:
    """PO-5: governed artifacts absent from *root*."""
    return [marker for marker in GOVERNED_MARKERS if not (root / marker).exists()]


def _exists_exactly(root: Path, relative: str) -> bool:
    """PO-14: does this path exist under exactly this name?

    `Path.exists()` asks the filesystem, and NTFS answers a different question
    than the harness is asking: `agents.md`, `.Beads/` and `.SEPTACORE.JSON`
    all satisfy it. Each component is therefore compared against the name the
    directory actually reports.
    """
    current = root
    for part in Path(relative).parts:
        try:
            names = {entry.name for entry in current.iterdir()}
        except OSError:
            return False
        if part not in names:
            return False
        current = current / part
    return True


def require_governed(root: Path) -> None:
    """PO-5/PO-13: refuse to report on a repository the harness was never
    installed into.

    A shared filename is a coincidence; an artifact the harness writes is a
    decision. Only the second is proof.
    """
    if any(_exists_exactly(root, marker) for marker in INSTALLED_MARKERS):
        return
    raise UngovernedRepositoryError(
        f"{root} carries none of {', '.join(INSTALLED_MARKERS)} - the harness "
        "was never installed here, so there is nothing to verify. Run "
        "`septacore init` to adopt it"
    )
