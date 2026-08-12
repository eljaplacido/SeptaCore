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
from pathlib import Path

from septacore import adopt, gate, memory, mutation, repomap, skills, traceability
from septacore.beads import BeadsLedger, LedgerNotFound, _format, default_ledger_path
from septacore.repo import UngovernedRepositoryError, require_governed, resolve_root


def _ledger(root: Path) -> BeadsLedger:
    return BeadsLedger(path=default_ledger_path(root))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="septacore", description=__doc__)
    parser.add_argument("--repo", default=None, help="repository to govern (PO-8)")

    # PO-8: --repo must work AFTER the subcommand too, which is where a person
    # naturally types it. SUPPRESS so an unused subcommand copy does not
    # overwrite the top-level value with None.
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repo", default=argparse.SUPPRESS, help="repository to govern")

    sub = parser.add_subparsers(dest="command")

    cp = sub.add_parser("check", help="run the deterministic gate", parents=[shared])
    cp.add_argument("--dry-run", action="store_true",
                    help="print what each step would run, execute nothing")

    for name, helptext in (
        ("ready", "dependency-aware ready work"),
        ("list", "every bead"),
        ("memory", "validate core memory"),
        ("trace", "specification traceability"),
        ("skills", "skill integrity"),
        ("mutants", "run the mutant catalog over the honesty rules"),
    ):
        sub.add_parser(name, help=helptext, parents=[shared])

    ip = sub.add_parser("init", help="adopt the harness into this repository",
                        parents=[shared])
    ip.add_argument("--dry-run", action="store_true", help="print, write nothing")
    ip.add_argument("--force", action="store_true", help="replace a declaration")
    ip.add_argument("--with-ledger", action="store_true", help="also create .beads/")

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

    # IN-2: `init` runs BEFORE the governed check, deliberately. PO-13 makes
    # .septacore.json the proof of installation and init is what writes it, so
    # a command gated on its own output could never run.
    if args.command == "init":
        forwarded = ["--repo", str(root)]
        for flag in ("dry_run", "force", "with_ledger"):
            if getattr(args, flag, False):
                forwarded.append("--" + flag.replace("_", "-"))
        return adopt.main(forwarded)

    # PO-10: say which repository this acted on, rather than leaving it inferred.
    print(f"[septacore] repository: {root}")
    try:
        require_governed(root)
    except UngovernedRepositoryError as exc:
        print(f"[septacore] NOT MEASURED - {exc}")
        return 2

    root_arg = ["--root", str(root)]
    try:
        if args.command == "check":
            # SPEC-0012: declared steps when the repo has them.
            forwarded = ["--repo", str(root)]
            if getattr(args, "dry_run", False):
                forwarded.append("--dry-run")  # DG-24
            return gate.main(forwarded)
        if args.command == "memory":
            return memory.main(root_arg)
        if args.command == "trace":
            return traceability.main(root_arg)
        if args.command == "skills":
            return skills.main(root_arg)
        if args.command == "mutants":
            # MU-7: a separate command, never a default gate stage. A check
            # that adds minutes to every local run gets bypassed.
            return mutation.main(["--repo", str(root)])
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
    except LedgerNotFound as exc:
        # BL-9: an absent ledger is a repository that has not adopted it, not
        # a broken one. Exit 2 keeps DG-7's meaning: could not measure.
        print(f"[septacore] NOT MEASURED - {exc}")
        return 2
    except KeyError as exc:
        print(f"error: no such bead {exc}")
        return 1
    except (ValueError, OSError) as exc:
        print(f"error: {exc}")
        return 1
    return 2


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
