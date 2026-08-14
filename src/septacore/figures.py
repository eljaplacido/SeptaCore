"""Published figures with live producers (SPEC-0015).

RM-6 generalised. `llms.txt` has never carried a stale-map defect because the
gate regenerates it and compares byte for byte; every other published number in
this repository was a claim with no link to whatever produced it, and four
consecutive remediation rounds each corrected one and shipped another.

Two artifacts, and the split between them is the whole design:

* a **figure** is recomputable from the present tree by a callable here, so it
  lives in the generated `FIGURES.md` and cannot go stale for a single commit;
* a **reading** is not -- a foreign repository, a past commit, a retired
  catalog, a timing -- so it lives dated in `specs/readings.jsonl`, and it is
  never corrected, because evidence edited to match today is destroyed
  evidence (FG-5).

Gate entry point::

    python -m septacore.figures --check   # fail if FIGURES.md is stale
    python -m septacore.figures --write   # regenerate it
"""

from __future__ import annotations

import argparse
import inspect
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

FIGURES_MD = "FIGURES.md"
READINGS = Path("specs") / "readings.jsonl"
REGENERATE_COMMAND = "python -m septacore.figures --write"

# FG-9: how prose points at a figure or a reading instead of restating it.
FIGURE_CITATION = re.compile(r"\[figure:\s*(?P<key>[A-Za-z0-9._\-]+)\]")
READING_CITATION = re.compile(
    r"\[reading:\s*(?P<subject>[^\]/@]+)/(?P<quantity>[^\]/@]+)@(?P<date>[^\]]+)\]"
)
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

READING_FIELDS = ("subject", "quantity", "value", "unit", "date", "source")

# FG-10: what the producers need in order to be about a real repository.
REQUIRED_PATHS = ("src/septacore", "AGENTS.md", "specs")


class UnfigurableRepository(RuntimeError):
    """FG-10: this root is not one whose figures these producers describe."""


class ProducerError(RuntimeError):
    """FG-12: a producer could not compute its figure."""


class ReadingsError(RuntimeError):
    """FG-6/FG-7: the readings ledger is malformed or contradicts itself."""


@dataclass(frozen=True)
class Figure:
    """One published quantity and the callable that produces it."""

    key: str
    quantity: str
    unit: str
    producer: str
    compute: Callable[[Path], object]


@dataclass(frozen=True)
class Reading:
    """One measurement of a past state or of another repository (FG-5)."""

    subject: str
    quantity: str
    value: object
    unit: str
    date: str
    source: str

    @property
    def identity(self) -> tuple[str, str, str, str]:
        """FG-6: what makes two rows the same measurement.

        The source is part of it, deliberately. `council` carries three
        overhead readings taken on one day, and ADR-0009 names which run each
        came from; keying on the date alone would forbid the evidence rather
        than the contradiction.
        """
        return (self.subject, self.quantity, self.date, self.source)


# --------------------------------------------------------------------------
# Producers. Each is a pure function of the governed root, stdlib only, and
# cheap enough to run on every gate invocation (FG-1).
# --------------------------------------------------------------------------


def _text(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


def _count_matching(root: Path, relative: str, pattern: str) -> int:
    return len(re.findall(pattern, _text(root, relative), re.MULTILINE))


def _python_lines(root: Path, relative: str) -> int:
    return sum(
        len(source.read_text(encoding="utf-8").splitlines())
        for source in sorted((root / relative).rglob("*.py"))
        if "__pycache__" not in source.parts
    )


PLATEAU = "specs/adr/0009-the-plateau.md"


def _plateau_criteria(root: Path) -> int:
    return _count_matching(root, PLATEAU, r"^\| \*\*P-\d+\*\*")


def _plateau_holding(root: Path) -> int:
    rows = re.findall(r"^\| \*\*P-\d+\*\*.*$", _text(root, PLATEAU), re.MULTILINE)
    return sum(1 for row in rows if "❌" not in row)


def _traceability(root: Path) -> tuple[int, int]:
    from septacore.traceability import Traceability

    trace = Traceability(root=root)
    declared = len(trace.requirements())
    return declared - len(trace.unreferenced()), declared


def _core_memory_ceiling(_root: Path) -> int:
    """Largest block `CoreMemory.render()` can emit, from its own constants."""
    from septacore.memory import MANIFEST_CAPS

    sections = [len(f"## Core memory ({name})\n\n") + cap for name, cap in MANIFEST_CAPS.items()]
    return sum(sections) + 2 * (len(sections) - 1)


def _system_prompt_ceiling(root: Path) -> int:
    """FG-1 for failure 6: `specs/0003` published ~10,477 with no derivation.

    It is arithmetically right today, which is what makes it dangerous: it
    reconstructs only through `getdoc`, and one character added to the
    TriageAgent docstring falsifies it with no signal anywhere.
    """
    from septacore.agents.triage import TriageAgent
    from septacore.repomap import MAX_CHARS

    identity = len(inspect.getdoc(TriageAgent) or "")
    # `render_system_prompt` joins its three blocks with "\n\n".
    return identity + 2 + _core_memory_ceiling(root) + 2 + MAX_CHARS


def _coerce_lines(_root: Path) -> int:
    from septacore import strategies

    return len(inspect.getsource(strategies._coerce).splitlines())


def _builtin_steps(root: Path) -> int:
    from septacore.gate import builtin_steps

    return len(builtin_steps(root))


def _exit_codes(_root: Path) -> int:
    from septacore import gate

    return len({gate.EXIT_PASS, gate.EXIT_FAILED, gate.EXIT_COULD_NOT_MEASURE,
                gate.EXIT_REGRESSED})


def _mutation_rules(root: Path) -> int:
    from septacore.mutation import _declared_requirements

    return len(_declared_requirements(root))


def _mutation_rules_without_mutant(root: Path) -> int:
    from septacore.mutation import CATALOG, _declared_requirements, covered_requirements

    return len(_declared_requirements(root) - covered_requirements(CATALOG))


def _repo_map_chars(root: Path) -> int:
    from septacore.repomap import RepoMap

    return len(RepoMap(root=root).render())


def STRUCTURAL(root: Path) -> list[Figure]:  # noqa: N802 - a table, named as one
    """FG-1: the declared table, in the order it renders.

    Hand-written, and FG-4 exists because of that: `RepoMap.render()`
    enumerates modules so none can be forgotten, and no renderer can enumerate
    the quantities nobody thought to publish.
    """
    from septacore import mutation
    from septacore.memory import MANIFEST_CAPS
    from septacore.repomap import MAX_CHARS

    return [
        Figure("articles", "constitutional articles", "count",
               "`^## Article` in AGENTS.md",
               lambda r: _count_matching(r, "AGENTS.md", r"^## Article")),
        Figure("specs", "numbered specifications", "count",
               "`specs/[0-9]*.md`",
               lambda r: len(list((r / "specs").glob("[0-9]*.md")))),
        Figure("adrs", "architecture decision records", "count",
               "`specs/adr/[0-9]*.md`",
               lambda r: len(list((r / "specs" / "adr").glob("[0-9]*.md")))),
        Figure("plateau.criteria", "plateau criteria declared", "count",
               f"table rows opening `**P-N**` in {PLATEAU}", _plateau_criteria),
        Figure("plateau.holding", "plateau criteria not marked false", "count",
               f"the same rows, minus those marked ❌ in {PLATEAU}", _plateau_holding),
        Figure("gate.builtin_steps", "steps a repository that declared nothing gets",
               "count", "`len(septacore.gate.builtin_steps(root))`", _builtin_steps),
        Figure("gate.exit_codes", "values in the gate's exit contract", "count",
               "distinct DG-7 exit constants in `septacore.gate`", _exit_codes),
        Figure("traceability.verified", "declared requirements an executing test names",
               "count", "`python -m septacore.traceability`",
               lambda r: _traceability(r)[0]),
        Figure("traceability.declared", "EARS requirements declared in specs/", "count",
               "`python -m septacore.traceability`", lambda r: _traceability(r)[1]),
        Figure("mutation.mutants", "mutants in the honesty catalog", "count",
               "`len(septacore.mutation.CATALOG)`",
               lambda _r: len(mutation.CATALOG)),
        Figure("mutation.honesty_rules", "gate honesty rules the catalog is measured against",
               "count", "DG-/GT- requirements reachable from specs/", _mutation_rules),
        # A set difference, not a subtraction. The catalog attacks two PO-
        # requirements that are not in the honesty surface at all, so
        # `honesty_rules - len(attacked)` reads 16 where the truth is 18 --
        # a figure arrived at by arithmetic over two other figures, which is
        # how "34 / 18" got published for a 32-rule surface.
        Figure("mutation.rules_without_mutant", "honesty rules carrying no mutant", "count",
               "`_declared_requirements(root) - covered_requirements(CATALOG)`",
               _mutation_rules_without_mutant),
        Figure("repomap.cap", "character cap on llms.txt", "chars",
               "`septacore.repomap.MAX_CHARS`", lambda _r: MAX_CHARS),
        Figure("repomap.chars", "rendered length of llms.txt", "chars",
               "`len(RepoMap(root).render())`", _repo_map_chars),
        Figure("memory.cap.memory_md", "character cap on MEMORY.md", "chars",
               "`septacore.memory.MANIFEST_CAPS`", lambda _r: MANIFEST_CAPS["MEMORY.md"]),
        Figure("memory.cap.user_md", "character cap on USER.md", "chars",
               "`septacore.memory.MANIFEST_CAPS`", lambda _r: MANIFEST_CAPS["USER.md"]),
        Figure("core_memory.ceiling", "largest core-memory block that can render", "chars",
               "the caps plus their section headers and joins", _core_memory_ceiling),
        Figure("system_prompt.ceiling", "largest system prompt that can be injected", "chars",
               "`len(getdoc(TriageAgent)) + 2 + core_memory.ceiling + 2 + repomap.cap`",
               _system_prompt_ceiling),
        Figure("strategies.coerce_lines", "source lines in `strategies._coerce`", "lines",
               "`len(inspect.getsource(_coerce).splitlines())`", _coerce_lines),
        Figure("src.lines", "source lines under src/septacore", "lines",
               "`*.py` under `src/septacore`, `__pycache__` excluded",
               lambda r: _python_lines(r, "src/septacore")),
        Figure("tests.lines", "source lines under tests", "lines",
               "`*.py` under `tests`, `__pycache__` excluded",
               lambda r: _python_lines(r, "tests")),
    ]


@dataclass(frozen=True)
class Figures:
    """The published-figure manifest for one governed root."""

    root: Path

    def describes_this_repository(self) -> bool:
        """FG-10: are these producers about a repository that exists here?"""
        return all((self.root / required).exists() for required in REQUIRED_PATHS)

    # --- readings ------------------------------------------------------

    def readings(self) -> list[Reading]:
        """FG-5/FG-6/FG-7: the dated ledger, validated on every read."""
        ledger = self.root / READINGS
        if not ledger.is_file():
            return []
        readings: list[Reading] = []
        for number, line in enumerate(ledger.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            where = f"{READINGS.as_posix()}:{number}"
            try:
                row = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ReadingsError(f"{where}: not valid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ReadingsError(f"{where}: a reading must be a JSON object")
            for field in READING_FIELDS:
                # FG-7: an undated reading is a present-tense claim, which is
                # exactly the shape of failure 4.
                if row.get(field) in (None, ""):
                    raise ReadingsError(f"{where}: reading omits {field!r}")
            if not ISO_DATE.match(str(row["date"])):
                raise ReadingsError(
                    f"{where}: date {row['date']!r} is not YYYY-MM-DD"
                )
            readings.append(Reading(
                subject=str(row["subject"]), quantity=str(row["quantity"]),
                value=row["value"], unit=str(row["unit"]),
                date=str(row["date"]), source=str(row["source"]),
            ))
        _reject_contradictions(readings)
        return sorted(readings, key=lambda r: (r.subject, r.quantity, r.date, r.source))

    # --- figures -------------------------------------------------------

    def figures(self) -> list[Figure]:
        """FG-1/FG-8: the structural table, plus one count per reading pair."""
        table = STRUCTURAL(self.root)
        pairs: dict[tuple[str, str], int] = {}
        for reading in self.readings():
            pairs[(reading.subject, reading.quantity)] = (
                pairs.get((reading.subject, reading.quantity), 0) + 1
            )
        for (subject, quantity), total in sorted(pairs.items()):
            table.append(Figure(
                key=f"{subject}.{quantity}.readings",
                quantity=f"recorded readings of {quantity} on `{subject}`",
                unit="count",
                producer=f"rows in `{READINGS.as_posix()}`",
                # B023 does not apply: total is bound per iteration by default.
                compute=(lambda _r, n=total: n),
            ))
        return table

    def rows(self) -> list[tuple[Figure, object]]:
        """FG-12: every figure with its value, or a failure naming the key."""
        computed: list[tuple[Figure, object]] = []
        for figure in self.figures():
            try:
                computed.append((figure, figure.compute(self.root)))
            except Exception as exc:  # noqa: BLE001 - re-raised, named, below
                raise ProducerError(
                    f"{figure.key}: producer failed: {type(exc).__name__}: {exc}"
                ) from exc
        return computed

    # --- citations -----------------------------------------------------

    def documents(self) -> list[Path]:
        """FG-9: the prose this stage reads. The generated manifest is not in
        it -- a file the gate rewrites cannot carry a dangling reference."""
        found = [p for p in sorted(self.root.glob("*.md")) if p.name != FIGURES_MD]
        found += sorted((self.root / "specs").rglob("*.md"))
        return found

    def dangling_citations(self) -> list[str]:
        """FG-9: citations of a figure or reading that does not exist."""
        keys = {figure.key for figure in self.figures()}
        recorded = {(r.subject, r.quantity, r.date) for r in self.readings()}
        dangling: list[str] = []
        for document in self.documents():
            relative = document.relative_to(self.root).as_posix()
            text = document.read_text(encoding="utf-8")
            for match in FIGURE_CITATION.finditer(text):
                if match.group("key") not in keys:
                    dangling.append(f"{relative} cites {match.group(0)}, which no figure defines")
            for match in READING_CITATION.finditer(text):
                identity = (
                    match.group("subject").strip(),
                    match.group("quantity").strip(),
                    match.group("date").strip(),
                )
                if identity not in recorded:
                    dangling.append(
                        f"{relative} cites {match.group(0)}, which the readings ledger does "
                        "not hold"
                    )
        return dangling

    # --- the RM-6 contract ---------------------------------------------

    def render(self) -> str:
        """FG-2/FG-4: the manifest, as deterministic markdown."""
        lines = [
            "# SeptaCore figures",
            "",
            "**Generated. Do not edit by hand.** Every value below is the return of a",
            f"callable in `src/septacore/figures.py`; `{REGENERATE_COMMAND}` writes this",
            "file and the gate regenerates it and compares byte for byte on every run",
            "(SPEC-0015, FG-3). Hand-editing a value here is the defect this file exists",
            "to make impossible.",
            "",
            "**Scope, stated in the negative.** This file warrants nothing about any number",
            "that is not a row below. It is not a census of every number in this repository",
            "and it never becomes one: the table is hand-written, so a quantity nobody",
            "thought to add is unprotected. A bolded completeness warranty over a table that",
            "was true of eight of its eleven rows is one of the seven defects that produced",
            "this mechanism (FG-4).",
            "",
            "Prose cites rather than restates. The two forms are read by the gate, which",
            "fails on a citation neither table below defines (FG-9):",
            "",
            "- a figure, by key, in square brackets after the word `figure` and a colon;",
            "- a reading, likewise after `reading`, as `subject/quantity@YYYY-MM-DD`.",
            "",
            "## Figures",
            "",
            "Recomputed from this tree on every gate run.",
            "",
            "| Key | Quantity | Value | Unit | Producer |",
            "| :--- | :--- | ---: | :--- | :--- |",
        ]
        for figure, value in self.rows():
            lines.append(
                f"| `{figure.key}` | {figure.quantity} | {value} | {figure.unit} "
                f"| {figure.producer} |"
            )
        lines += [
            "",
            "## Readings",
            "",
            "Measurements of a past state, another repository, or a retired catalog (FG-5).",
            "**Never recomputed and never corrected** -- a reading edited to agree with",
            f"today is destroyed evidence. Recorded in `{READINGS.as_posix()}`.",
            "",
            "| Subject | Quantity | Value | Unit | Date | Source |",
            "| :--- | :--- | ---: | :--- | :--- | :--- |",
        ]
        for reading in self.readings():
            lines.append(
                f"| `{reading.subject}` | {reading.quantity} | {reading.value} "
                f"| {reading.unit} | {reading.date} | {reading.source} |"
            )
        lines.append("")
        return "\n".join(lines)

    def path(self) -> Path:
        """FG-2: location of the committed rendering."""
        return self.root / FIGURES_MD

    def is_stale(self) -> bool:
        """FG-3: True when the committed manifest differs from a fresh one."""
        committed = self.path()
        if not committed.is_file():
            return True
        return committed.read_text(encoding="utf-8") != self.render()

    def write(self) -> Path:
        """FG-2: persist the rendering to FIGURES.md."""
        target = self.path()
        target.write_text(self.render(), encoding="utf-8")
        return target


def _reject_contradictions(readings: list[Reading]) -> None:
    """FG-6: one measurement may not hold two values."""
    seen: dict[tuple[str, str, str, str], Reading] = {}
    for reading in readings:
        previous = seen.get(reading.identity)
        if previous is not None and previous.value != reading.value:
            raise ReadingsError(
                f"{reading.subject}/{reading.quantity}@{reading.date} "
                f"({reading.source}) is recorded both as {previous.value} and as "
                f"{reading.value}; two runs are two readings, so say which"
            )
        seen[reading.identity] = reading


def main(argv: list[str] | None = None) -> int:
    """Gate entry point: --check verifies freshness, the ledger and citations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if stale")
    mode.add_argument("--write", action="store_true", help="regenerate FIGURES.md")
    args = parser.parse_args(argv)

    manifest = Figures(root=Path(args.root).resolve())

    # FG-10: refuse rather than publish a table about a repository that is not
    # the one these producers describe.
    if not manifest.describes_this_repository():
        missing = ", ".join(r for r in REQUIRED_PATHS if not (manifest.root / r).exists())
        print(
            f"[figures] COULD NOT MEASURE - {manifest.root} has no {missing}, and these "
            "producers name SeptaCore's own quantities. Nothing was written"
        )
        return 2

    try:
        if args.write:
            print(f"[figures] wrote {manifest.write()}")
            return 0
        dangling = manifest.dangling_citations()
        total = len(manifest.rows())
        stale = manifest.is_stale()
    except ReadingsError as exc:
        print(f"[figures] RED - {exc}")
        return 1
    except ProducerError as exc:
        print(f"[figures] RED - {exc}")
        return 1

    for citation in dangling:
        print(f"[figures] RED - {citation}")
    if dangling:
        return 1
    if stale:
        print(f"[figures] RED - {FIGURES_MD} is stale; run: {REGENERATE_COMMAND}")
        return 1
    print(
        f"[figures] GREEN - {total} figures match their producers, "
        f"{len(manifest.readings())} readings dated"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
