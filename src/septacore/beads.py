"""Deterministic beads ledger over .beads/issues.jsonl (SPEC-0001).

Pure deterministic tooling — no inference anywhere in this module. Agents
use this as their only write path to the issue ledger (AGENTS.md,
Article IV).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = frozenset({"ready", "in_progress", "blocked", "closed"})
VALID_TYPES = frozenset({"bug", "epic", "feature", "task", "chore"})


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

    def load(self) -> list[Bead]:
        """BL-1: parse one bead per JSONL line."""
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [Bead.from_record(json.loads(line)) for line in lines if line.strip()]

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
        pattern = re.compile(rf"^{re.escape(self.id_prefix)}-(\d+)$")
        numbers = [int(m.group(1)) for b in beads if (m := pattern.match(b.id))]
        return f"{self.id_prefix}-{max(numbers, default=0) + 1}"

    def _write(self, beads: list[Bead]) -> None:
        text = "\n".join(json.dumps(b.to_record()) for b in beads) + "\n"
        self.path.write_text(text, encoding="utf-8")
