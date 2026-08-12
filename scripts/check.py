"""Deterministic check routine -- the single verification entry point.

Every RED/GREEN confirmation in the TDD Iron Rail (AGENTS.md, Article I) runs
through this script, so humans, CI, and agents all see the same gate.

It is a shim, deliberately. The gate itself is `septacore.gate` (SPEC-0012),
and this file exists so the path AGENTS.md and CI name keeps working and keeps
working *without* an install -- the sys.path line below is what lets the gate
run from a bare checkout. There were three implementations of "the gate" and
only one of them honoured a repository's own `.septacore.json`; this one now
delegates rather than being a fourth opinion (septa-95).

Usage: python scripts/check.py [--repo PATH]
Exit codes are DG-7's: 0 pass, 1 a blocking step failed, 2 could not measure,
3 an advisory or ratchet step regressed.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from septacore.gate import main  # noqa: E402  (path set above so this runs uninstalled)

__all__ = ["main"]


if __name__ == "__main__":
    raise SystemExit(main())
