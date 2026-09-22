"""Deterministic beads ledger over .beads/issues.jsonl (SPEC-0001).

Pure deterministic tooling — no inference anywhere in this module. Agents
use this as their only write path to the issue ledger (AGENTS.md,
Article IV).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = frozenset({"ready", "in_progress", "blocked", "closed"})
VALID_TYPES = frozenset({"bug", "epic", "feature", "task", "chore"})


# BL-10: how long to wait for another writer, and how often to look.
LOCK_TIMEOUT = 10.0
LOCK_POLL = 0.01


class LedgerBusy(RuntimeError):
    """BL-10: another process holds the ledger lock."""


class LedgerNotFound(RuntimeError):
    """BL-9: the ledger file does not exist.

    A repository that has not adopted the ledger is a normal state, not a
    crash. `septacore init --with-ledger` is the remedy.
    """


#: BL-12: how long a ref scan may take before allocation gives up on it. The
#: scan is an improvement on a working-tree read, never a precondition for it.
REF_SCAN_TIMEOUT = 15.0


class DuplicateBeadId(RuntimeError):
    """BL-13: two beads share an id, and there is no amend path to fix it."""


def _git(root: Path, *args: str, stdin: str | None = None) -> str | None:
    """One git call, or None if git cannot be run here at all."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, input=stdin,
            timeout=REF_SCAN_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def ids_across_refs(ledger_path: Path, prefix: str) -> set[str]:
    """BL-12: every id this repository has minted at any ref.

    Two `git` calls regardless of how many refs exist: one to list them, one
    `cat-file --batch` over `<sha>:<ledger path>`. A ref whose tree has no
    ledger answers `missing` and is skipped.

    Returns an empty set outside a repository, when git is absent, or when the
    scan times out. That is deliberate -- a scan that cannot run must not stop
    a bead being created, it must only fail to improve on the working tree.
    """
    toplevel_out = _git(ledger_path.parent, "rev-parse", "--show-toplevel")
    if not toplevel_out:
        return set()
    root = Path(toplevel_out.strip())
    try:
        relative = ledger_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return set()

    refs_out = _git(root, "for-each-ref", "--format=%(objectname)")
    if refs_out is None:
        return set()
    shas = sorted({line.strip() for line in refs_out.splitlines() if line.strip()})
    if not shas:
        return set()

    batch = _git(root, "cat-file", "--batch",
                 stdin="".join(f"{sha}:{relative}" + chr(10) for sha in shas))
    if batch is None:
        return set()

    found: set[str] = set()
    for line in batch.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue  # a header, a `missing` line, or a blank
        try:
            record = json.loads(line)
        except ValueError:
            continue
        identifier = record.get("id")
        if isinstance(identifier, str) and identifier.startswith(f"{prefix}-"):
            found.add(identifier)
    return found


class MixedLedgerPrefixes(RuntimeError):
    """BL-15: one ledger, two numbering schemes."""


#: BL-14: what a derived prefix may contain. Anything else collapses to a
#: hyphen, and a leading or trailing one is dropped.
_PREFIX_SAFE = re.compile(r"[^a-z0-9]+")


def _declared_prefix(root: Path) -> str | None:
    """BL-14 order one: `{"ledger": {"prefix": "..."}}` in the declaration."""
    declaration = root / ".septacore.json"
    if not declaration.is_file():
        return None
    try:
        payload = json.loads(declaration.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        # DG-2's stance: an unusable declaration is not a silent default. The
        # gate reports it; the ledger simply declines to read a prefix from it.
        return None
    ledger = payload.get("ledger") if isinstance(payload, dict) else None
    prefix = ledger.get("prefix") if isinstance(ledger, dict) else None
    return prefix if isinstance(prefix, str) and prefix else None


def _prefixes_in(path: Path) -> set[str]:
    """Every prefix the ledger's own records already use."""
    if not path.is_file():
        return set()
    found: set[str] = set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            identifier = json.loads(line).get("id")
        except ValueError:
            continue
        if isinstance(identifier, str) and "-" in identifier:
            found.add(identifier.rsplit("-", 1)[0])
    return found


def derive_prefix(root: Path) -> str:
    """BL-14 order three: the repository's identity, sanitised.

    The git remote basename where there is one, else the directory name. This
    is a derivation rather than a guess -- it is the same identity `init` uses
    to recognise the project -- and it only ever runs against an empty ledger.
    """
    name: str | None = None
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=REF_SCAN_TIMEOUT,
        )
        if result.returncode == 0 and result.stdout.strip():
            name = result.stdout.strip().rstrip("/").rsplit("/", 1)[-1]
            name = name.removesuffix(".git")
    except (OSError, subprocess.SubprocessError):
        name = None
    if not name:
        name = root.resolve().name
    cleaned = _PREFIX_SAFE.sub("-", name.lower()).strip("-")
    return cleaned or "project"


def resolve_prefix(root: Path, ledger_path: Path) -> str:
    """BL-14: declared, then the ledger's own history, then derived.

    Order two is load-bearing. Deriving on every call means a directory rename
    starts a second numbering scheme inside one ledger, and ids are immutable,
    so both would be permanent.
    """
    declared = _declared_prefix(root)
    if declared:
        return declared
    existing = _prefixes_in(ledger_path)
    if len(existing) > 1:
        raise MixedLedgerPrefixes(
            f"{ledger_path} mixes prefixes: {', '.join(sorted(existing))}. "
            "Two numbering schemes in one file make two beads with the same "
            "number look interchangeable, and BL-12's uniqueness does not hold "
            "across them."
        )
    if existing:
        return existing.pop()
    return derive_prefix(root)


@dataclass(frozen=True)
class Bead:
    """One work item: a single JSONL record in the ledger (BL-1)."""

    id: str
    type: str
    title: str
    priority: int = 2
    status: str = "ready"
    deps: tuple[str, ...] = ()
    provenance: str = ""
    created: str = ""

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> Bead:
        return cls(
            id=record["id"],
            type=record["type"],
            title=record["title"],
            priority=record.get("priority", 2),
            status=record.get("status", "ready"),
            deps=tuple(record.get("deps", ())),
            provenance=record.get("provenance", ""),
            created=record.get("created", ""),
        )

    def to_record(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "priority": self.priority,
            "status": self.status,
            "title": self.title,
            "deps": list(self.deps),
            "provenance": self.provenance,
            "created": self.created,
        }


@dataclass
class BeadsLedger:
    """Typed, dependency-aware interface to the Git-bound issue ledger."""

    path: Path
    id_prefix: str = "septa"

    def load(self) -> list[Bead]:  # noqa: D402
        """BL-1: parse one bead per JSONL line."""
        if not self.path.is_file():
            # BL-9: report the absence, never a FileNotFoundError.
            raise LedgerNotFound(
                f"no ledger at {self.path} - run `septacore init --with-ledger`"
            )
        lines = self.path.read_text(encoding="utf-8").splitlines()
        beads = [Bead.from_record(json.loads(line)) for line in lines if line.strip()]
        # BL-13: refuse a duplicate rather than pick one. There is no amend
        # path and no reopen (septa-133/134), so a duplicate that reaches the
        # trunk is unrecoverable in band -- the only safe moment to object is
        # the first command that reads it, not the merge that buries it.
        counts = Counter(bead.id for bead in beads)
        duplicates = sorted(i for i, n in counts.items() if n > 1)
        if duplicates:
            raise DuplicateBeadId(
                f"{self.path} contains duplicate id(s): {', '.join(duplicates)}. "
                "Two branches minted the same number (BL-12); the ledger cannot "
                "say which record is which, and there is no amend path."
            )
        return beads

    def get(self, bead_id: str) -> Bead:
        """Fetch a single bead; KeyError if unknown."""
        for bead in self.load():
            if bead.id == bead_id:
                return bead
        raise KeyError(bead_id)

    def ready(self) -> list[Bead]:
        """BL-2/BL-3: ready-status beads whose deps are all closed,
        ordered by priority tier ascending."""
        beads = self.load()
        status_by_id = {b.id: b.status for b in beads}
        ready = [
            b
            for b in beads
            if b.status == "ready"
            and all(status_by_id.get(dep) == "closed" for dep in b.deps)
        ]
        return sorted(ready, key=lambda b: b.priority)

    def create(
        self,
        *,
        type: str,
        title: str,
        provenance: str,
        priority: int = 2,
        deps: tuple[str, ...] = (),
        created: str = "",
    ) -> Bead:
        """BL-4/BL-7: append discovered work with auto id + provenance."""
        if type not in VALID_TYPES:
            raise ValueError(f"invalid type {type!r}; expected one of {sorted(VALID_TYPES)}")
        if not provenance:
            raise ValueError("provenance is mandatory (AGENTS.md, Article IV)")
        # BL-10: read, allocate and write under one lock. Allocating the id
        # outside it is what let two callers both take septa-4.
        with self._exclusive():
            beads = self.load()
            known_ids = {b.id for b in beads}
            unknown = [d for d in deps if d not in known_ids]
            if unknown:
                raise ValueError(f"unknown dependencies: {', '.join(unknown)}")
            bead = Bead(
                id=self._next_id(beads),
                type=type,
                title=title,
                priority=priority,
                status="ready",
                deps=tuple(deps),
                provenance=provenance,
                created=created or datetime.now(timezone.utc).date().isoformat(),
            )
            self._write(beads + [bead])
        return bead

    def set_status(self, bead_id: str, status: str) -> Bead:
        """BL-5/BL-6: persist a status transition, preserving other records."""
        if status not in VALID_STATUSES:
            raise ValueError(f"invalid status {status!r}; expected one of {sorted(VALID_STATUSES)}")
        with self._exclusive():  # BL-10
            beads = self.load()
            if bead_id not in {b.id for b in beads}:
                raise KeyError(bead_id)
            updated_bead: Bead | None = None
            updated_list: list[Bead] = []
            for bead in beads:
                if bead.id == bead_id:
                    bead = replace(bead, status=status)
                    updated_bead = bead
                updated_list.append(bead)
            self._write(updated_list)
        assert updated_bead is not None
        return updated_bead

    def _next_id(self, beads: list[Bead]) -> str:
        """BL-12: above every id at every ref, not just this working tree.

        The working tree alone is what let two branches cut from one commit
        mint the same number, five times in one session (septa-155). A ref scan
        sees any branch or tag in this clone. It does NOT see a branch that
        exists only on an unfetched remote, which is why BL-13 refuses a
        duplicate at read time rather than trusting this to be sufficient.
        """
        pattern = re.compile(rf"^{re.escape(self.id_prefix)}-(\d+)$")
        known = {b.id for b in beads} | ids_across_refs(self.path, self.id_prefix)
        numbers = [int(m.group(1)) for i in known if (m := pattern.match(i))]
        return f"{self.id_prefix}-{max(numbers, default=0) + 1}"

    def _write(self, beads: list[Bead]) -> None:
        """BL-10: replace the ledger in one step, never truncate it in place.

        A process killed between opening the file and the last write left a
        half-written ledger. Writing a sibling temporary file and then
        `os.replace` is atomic on POSIX and on Windows, so a reader sees either
        the old ledger or the new one and never something in between.
        """
        text = "\n".join(json.dumps(b.to_record()) for b in beads) + "\n"
        temporary = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        temporary.write_text(text, encoding="utf-8")
        try:
            os.replace(temporary, self.path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        """BL-10: serialise the read-modify-write across processes.

        Measured without it: six concurrent `septacore create` calls produced
        four beads, two allocated the same id, one lost -- and every caller
        exited 0. Article IV makes create the only sanctioned write path, so an
        agent fleet loses work and nothing says so.

        An exclusive-create lock file rather than fcntl or msvcrt, because it
        is one mechanism on both platforms and needs no dependency (ADR-0001).
        A lock older than the timeout is treated as abandoned, so a crashed
        process cannot wedge the ledger permanently.

        BL-11: a held lock is refused with two different errors, and waiting on
        only one of them is why BL-10 stayed false on Windows. POSIX says
        `EEXIST`; Windows says `EACCES` while the previous holder's unlink is
        still pending. Both mean "someone else has it, come back in 10ms", so
        both are waited out and neither is a reason to abandon a write. A
        location that is genuinely unwritable refuses for the whole timeout and
        surfaces as `LedgerBusy` with that refusal attached -- slower to report
        than a bare raise, but it cannot be mistaken for a lost bead.
        """
        lock = self.path.with_name(f"{self.path.name}.lock")
        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except (FileExistsError, PermissionError) as refusal:  # BL-11
                if time.monotonic() > deadline:
                    try:
                        stale = time.time() - lock.stat().st_mtime > LOCK_TIMEOUT
                    except OSError:
                        stale = False
                    if stale:
                        lock.unlink(missing_ok=True)
                        deadline = time.monotonic() + LOCK_TIMEOUT
                        continue
                    raise LedgerBusy(
                        f"{lock} is held; another write is in progress. Remove "
                        "it if no other process is running"
                    ) from refusal
                time.sleep(LOCK_POLL)
        try:
            yield
        finally:
            lock.unlink(missing_ok=True)


def default_ledger_path(root: str | Path | None = None) -> Path:
    """BC-7/PO-3: the governed repository's ledger.

    Resolved through SPEC-0011, never from this module's location: installed
    into a virtualenv, `__file__` would point the ledger at site-packages
    rather than at the project.
    """
    from septacore.repo import resolve_root

    return resolve_root(root) / ".beads" / "issues.jsonl"


def ledger_for(root: str | Path | None = None) -> BeadsLedger:
    """BL-14: the governed repository's ledger, under its own prefix.

    Every entry point goes through here. A resolution rule that a caller can
    bypass is a rule that a caller will bypass -- septa-140 is the record of a
    requirement satisfied by a function nothing invoked.
    """
    path = default_ledger_path(root)
    return BeadsLedger(path=path, id_prefix=resolve_prefix(path.parent.parent, path))


def _format(bead: Bead) -> str:
    return f"{bead.id:<10} p{bead.priority}  {bead.status:<12} {bead.title}"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m septacore.beads",
        description="Deterministic CLI over the Git-bound beads ledger (SPEC-0004).",
    )
    parser.add_argument("--ledger", type=Path, default=None, help="path to issues.jsonl")
    subcommands = parser.add_subparsers(dest="command")

    subcommands.add_parser("list", help="print every bead")
    subcommands.add_parser("ready", help="print dependency-aware ready work")

    create = subcommands.add_parser("create", help="append a new bead")
    # Domain validation stays with the ledger (SPEC-0001), so argparse does not
    # duplicate VALID_TYPES and cannot bypass main()'s exit-code contract.
    create.add_argument(
        "--type", required=True, help=f"one of {', '.join(sorted(VALID_TYPES))}"
    )
    create.add_argument("--title", required=True)
    create.add_argument("--provenance", required=True, help="parent task or origin")
    create.add_argument("--priority", type=int, default=2, choices=range(5))
    create.add_argument("--deps", nargs="*", default=[])

    # PO-9: claiming work must be reachable through a sanctioned command;
    # BL-6 defines in_progress and Article IV forbids hand-editing the file.
    claim = subcommands.add_parser("claim", help="take a bead (ready -> in_progress)")
    claim.add_argument("bead_id")

    close = subcommands.add_parser("close", help="mark a bead closed")
    close.add_argument("bead_id")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """BC-1..BC-8: deterministic CLI over the ledger."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_usage()
        return 2

    ledger = (BeadsLedger(path=args.ledger,
                          id_prefix=resolve_prefix(args.ledger.parent.parent,
                                                  args.ledger))
              if args.ledger else ledger_for())
    try:
        if args.command == "list":
            for bead in ledger.load():
                print(_format(bead))
        elif args.command == "ready":
            for bead in ledger.ready():
                print(_format(bead))
        elif args.command == "create":
            bead = ledger.create(
                type=args.type,
                title=args.title,
                provenance=args.provenance,
                priority=args.priority,
                deps=tuple(args.deps),
            )
            print(f"created {bead.id}: {bead.title}")
        elif args.command == "claim":
            bead = ledger.set_status(args.bead_id, "in_progress")
            print(f"{bead.id} -> in_progress: {bead.title}")
        elif args.command == "close":
            bead = ledger.set_status(args.bead_id, "closed")
            print(f"{bead.id} -> closed: {bead.title}")
    except KeyError as exc:
        print(f"error: no such bead {exc}")
        return 1
    except (ValueError, OSError) as exc:
        print(f"error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
