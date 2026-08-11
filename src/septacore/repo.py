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
GOVERNED_MARKERS = ("AGENTS.md", "specs", ".beads", "scripts/check.py")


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


def require_governed(root: Path) -> None:
    """PO-5: refuse to report on a repository the harness was never installed
    into. A tree with no artifacts is unmeasured, not green."""
    missing = missing_markers(root)
    if len(missing) == len(GOVERNED_MARKERS):
        raise UngovernedRepositoryError(
            f"{root} carries none of {', '.join(GOVERNED_MARKERS)} - "
            "it has no SeptaCore harness installed, so there is nothing to verify"
        )
