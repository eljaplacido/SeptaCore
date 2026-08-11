"""The `septacore` console entry point (SPEC-0011, PO-7..PO-10).

One command, so daily operation needs neither `python -m` nor knowledge of
module paths, and every subcommand acts on the *governed* repository rather
than on the harness's own checkout.

    septacore check              run the gate
    septacore ready              dependency-aware ready work
    septacore claim septa-12     take it (ready -> in_progress)
    septacore close septa-12     finish it
    septacore map --write        regenerate the repository map

Every subcommand accepts ``--repo``; without it the root is resolved through
SPEC-0011's precedence.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from septacore import gate, memory, repomap, skills, traceability
from septacore.beads import BeadsLedger, _format, default_ledger_path
from septacore.repo import UngovernedRepositoryError, require_governed, resolve_root

# PO-7: the stages the gate runs, as (name, module-or-args). Kept in step
# with scripts/check.py by a test, so the two entry points cannot diverge.
GATE_STAGES: list[tuple[str, list[str]]] = [
    ("lint (ruff)", ["-m", "ruff", "check", "src", "tests", "scripts"]),
    ("core memory caps", ["-m", "septacore.memory"]),
    ("repo map freshness", ["-m", "septacore.repomap", "--check"]),
    ("spec traceability", ["-m", "septacore.traceability"]),
    ("skill integrity", ["-m", "septacore.skills"]),
    ("unit tests", ["-m", "pytest"]),
]


def _ledger(root: Path) -> BeadsLedger:
    return BeadsLedger(path=default_ledger_path(root))


def _run_gate(root: Path) -> int:
    for name, args in GATE_STAGES:
        print(f"[check] {name}", flush=True)
        result = subprocess.run(
            [sys.executable, *args], cwd=root, check=False, stdin=subprocess.DEVNULL
        )
        if result.returncode != 0:
            print(f"[check] RED - {name} failed (exit {result.returncode})")
            return result.returncode
    print("[check] GREEN - all checks passed")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="septacore", description=__doc__)
    parser.add_argument("--repo", default=None, help="repository to govern (PO-8)")

    # PO-8: --repo must work AFTER the subcommand too, which is where a person
    # naturally types it. SUPPRESS so an unused subcommand copy does not
    # overwrite the top-level value with None.
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repo", default=argparse.SUPPRESS, help="repository to govern")

    sub = parser.add_subparsers(dest="command")

    for name, helptext in (
        ("check", "run the deterministic gate"),
        ("ready", "dependency-aware ready work"),
        ("list", "every bead"),
        ("memory", "validate core memory"),
        ("trace", "specification traceability"),
        ("skills", "skill integrity"),
    ):
        sub.add_parser(name, help=helptext, parents=[shared])

    mp = sub.add_parser("map", help="repository map", parents=[shared])
    mode = mp.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")

    for name, helptext in (
        ("claim", "take a bead (ready -> in_progress)"),
        ("close", "finish a bead"),
    ):
        p = sub.add_parser(name, help=helptext, parents=[shared])
        p.add_argument("bead_id")

    create = sub.add_parser("create", help="log discovered work", parents=[shared])
    create.add_argument("--type", required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--provenance", required=True, help="what caused this")
    create.add_argument("--priority", type=int, default=2, choices=range(5))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.command:
        build_parser().print_help()
        return 2

    root = resolve_root(getattr(args, "repo", None))
    # PO-10: say which repository this acted on, rather than leaving it inferred.
    print(f"[septacore] repository: {root}")
    try:
        require_governed(root)
    except UngovernedRepositoryError as exc:
        print(f"[septacore] NOT MEASURED - {exc}")
        return 1

    root_arg = ["--root", str(root)]
    try:
        if args.command == "check":
            # SPEC-0012: declared steps when the repo has them.
            return gate.main(["--repo", str(root)])
        if args.command == "memory":
            return memory.main(root_arg)
        if args.command == "trace":
            return traceability.main(root_arg)
        if args.command == "skills":
            return skills.main(root_arg)
        if args.command == "map":
            return repomap.main([*root_arg, "--write" if args.write else "--check"])
        if args.command in {"ready", "list"}:
            ledger = _ledger(root)
            beads = ledger.ready() if args.command == "ready" else ledger.load()
            for bead in beads:
                print(_format(bead))
            return 0
        if args.command == "claim":
            bead = _ledger(root).set_status(args.bead_id, "in_progress")
            print(f"{bead.id} -> in_progress: {bead.title}")
            return 0
        if args.command == "close":
            bead = _ledger(root).set_status(args.bead_id, "closed")
            print(f"{bead.id} -> closed: {bead.title}")
            return 0
        if args.command == "create":
            bead = _ledger(root).create(
                type=args.type,
                title=args.title,
                provenance=args.provenance,
                priority=args.priority,
            )
            print(f"created {bead.id}: {bead.title}")
            return 0
    except KeyError as exc:
        print(f"error: no such bead {exc}")
        return 1
    except (ValueError, OSError) as exc:
        print(f"error: {exc}")
        return 1
    return 2


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
