"""Deterministic check routine — the single verification entry point.

Every RED/GREEN confirmation in the TDD Iron Rail (AGENTS.md, Article I)
runs through this script, so humans, CI, and agents all see the same gate.

Usage: python scripts/check.py
Exit code 0 = green, non-zero = red.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from septacore.repo import (  # noqa: E402  (path set above so this runs uninstalled)
    UngovernedRepositoryError,
    require_governed,
    resolve_root,
)

CHECKS: list[tuple[str, list[str]]] = [
    ("lint (ruff)", [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts"]),
    ("core memory caps", [sys.executable, "-m", "septacore.memory"]),
    ("repo map freshness", [sys.executable, "-m", "septacore.repomap", "--check"]),
    ("spec traceability", [sys.executable, "-m", "septacore.traceability"]),
    ("skill integrity", [sys.executable, "-m", "septacore.skills"]),
    ("unit tests", [sys.executable, "-m", "pytest"]),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the deterministic gate.")
    parser.add_argument("--repo", default=None, help="repository to govern (PO-2)")
    args = parser.parse_args(argv)

    root = resolve_root(args.repo)
    try:
        # PO-5: a tree the harness was never installed into is NOT MEASURED.
        require_governed(root)
    except UngovernedRepositoryError as exc:
        print(f"[check] NOT MEASURED - {exc}")
        return 1

    # PO-4: name the governed root before the first stage, so a run against
    # the wrong tree is visible in line one rather than inferred afterwards.
    print(f"[check] repository: {root}", flush=True)

    for name, cmd in CHECKS:
        print(f"[check] {name}: {' '.join(cmd)}", flush=True)
        result = subprocess.run(cmd, cwd=root, check=False)
        if result.returncode != 0:
            print(f"[check] RED - {name} failed (exit {result.returncode})")
            return result.returncode
    print("[check] GREEN - all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
