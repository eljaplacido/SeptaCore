"""Deterministic check routine — the single verification entry point.

Every RED/GREEN confirmation in the TDD Iron Rail (AGENTS.md, Article I)
runs through this script, so humans, CI, and agents all see the same gate.

Usage: python scripts/check.py
Exit code 0 = green, non-zero = red.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CHECKS: list[tuple[str, list[str]]] = [
    ("lint (ruff)", [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts"]),
    ("core memory caps", [sys.executable, "-m", "septacore.memory"]),
    ("repo map freshness", [sys.executable, "-m", "septacore.repomap", "--check"]),
    ("spec traceability", [sys.executable, "-m", "septacore.traceability"]),
    ("skill integrity", [sys.executable, "-m", "septacore.skills"]),
    ("unit tests", [sys.executable, "-m", "pytest"]),
]


def main() -> int:
    for name, cmd in CHECKS:
        print(f"[check] {name}: {' '.join(cmd)}", flush=True)
        result = subprocess.run(cmd, cwd=REPO_ROOT, check=False)
        if result.returncode != 0:
            print(f"[check] RED - {name} failed (exit {result.returncode})")
            return result.returncode
    print("[check] GREEN - all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
