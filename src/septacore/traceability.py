"""Specification-to-test traceability gate (SPEC-0007).

Every EARS requirement declared in ``specs/`` must be referenced by at least
one test. An unreferenced requirement is a specification nobody verifies,
which reads identically to one that is verified - drift wearing the face of
authority.

Gate entry point::

    python -m septacore.traceability
"""

from __future__ import annotations

import argparse
import ast
import re
from dataclasses import dataclass
from pathlib import Path

# TR-1: a declaration looks like `- **RM-3 (Ubiquitous):** ...`
DECLARATION = re.compile(r"^- \*\*(?P<id>[A-Z]{2,4}-\d+)\s*\(", re.MULTILINE)


class UnparseableTestError(RuntimeError):
    """A test module could not be parsed, so its claims are unknown (TR-7)."""


def _claims_in(tree: ast.Module) -> list[str]:
    """TR-2: names and docstrings of test classes and test functions.

    Deliberately excludes module docstrings, module constants and string
    literals: naming a requirement in a test's name or docstring is a claim
    of coverage, whereas incidental text is not.
    """
    claims: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if not node.name.startswith("Test"):
                continue
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("test"):
                continue
        else:
            continue
        claims.append(node.name)
        docstring = ast.get_docstring(node)
        if docstring:
            claims.append(docstring)
    return claims


class UndecodableFile(RuntimeError):
    """TR-9: a file the stage cannot read as UTF-8."""


def _decoded(path: Path) -> str:
    """TR-9: read as UTF-8, or fail naming the file.

    TR-7 anticipated a file that does not PARSE and left the file that does not
    DECODE, which raises UnicodeDecodeError out of the stage -- a crash where a
    diagnostic belongs.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise UndecodableFile(f"{path} is not valid UTF-8: {exc}") from exc


@dataclass(frozen=True)
class Traceability:
    """Deterministic map from declared requirements to their test coverage."""

    root: Path

    def requirements(self) -> dict[str, Path]:
        """TR-1: every declared EARS identifier and the spec declaring it."""
        declared: dict[str, Path] = {}
        # TR-8: recursively. The repository map already recurses over this
        # same directory, so the two disagreed about what a specification is.
        for document in sorted((self.root / "specs").rglob("*.md")):
            text = _decoded(document)
            for match in DECLARATION.finditer(text):
                declared.setdefault(match.group("id"), document)
        return declared

    def coverage_claims(self) -> list[str]:
        """TR-2/TR-6/TR-7: the text that may legitimately claim coverage.

        Test function names and docstrings, plus the names and docstrings of
        the test classes enclosing them. Module-level prose is excluded.
        """
        claims: list[str] = []
        for source in sorted((self.root / "tests").rglob("*.py")):
            text = _decoded(source)
            try:
                tree = ast.parse(text, filename=str(source))
            except SyntaxError as exc:
                raise UnparseableTestError(f"{source.name}: {exc.msg}") from exc
            claims.extend(_claims_in(tree))
        return claims

    def referenced(self) -> set[str]:
        """TR-2: identifiers claimed by a test's name or docstring."""
        declared = self.requirements()
        if not declared:
            return set()
        corpus = "\n".join(self.coverage_claims())
        return {
            identifier
            for identifier in declared
            if re.search(_reference_pattern(identifier), corpus, re.IGNORECASE)
        }

    def unreferenced(self) -> dict[str, Path]:
        """TR-3: declared requirements that no test mentions."""
        covered = self.referenced()
        return {
            identifier: document
            for identifier, document in self.requirements().items()
            if identifier not in covered
        }


def _reference_pattern(identifier: str) -> str:
    """TR-2/TR-5: accept `PS-2`, `PS_2`, `ps2`; reject `PS-20` and `xps2`.

    A plain ``\\b`` cannot be used: the conventional form ``test_ps2_x``
    embeds the identifier between underscores, which are word characters.
    """
    prefix, _, number = identifier.partition("-")
    return rf"(?<![A-Za-z0-9]){re.escape(prefix)}[-_]?{number}(?![0-9])"


def _sort_key(identifier: str) -> tuple[str, int]:
    prefix, _, number = identifier.partition("-")
    return prefix, int(number)


def main(argv: list[str] | None = None) -> int:
    """Gate entry point: fail when any requirement is unverified."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args(argv)

    traceability = Traceability(root=Path(args.root).resolve())
    # TR-9: the guard must enclose the FIRST read, not only the second. This
    # count was taken outside the try below, so a single non-UTF-8 byte in a
    # specification raised straight out of the stage.
    try:
        total = len(traceability.requirements())
    except UndecodableFile as exc:
        print(f"[traceability] RED - {exc}")
        return 1
    if total == 0:
        # GT-6: "0/0 verified" is an absence reported as a success.
        print("[traceability] NOT MEASURED - no EARS requirements declared in specs/")
        return 1
    try:
        orphans = traceability.unreferenced()
    except UndecodableFile as exc:
        # TR-9: a crash is where a diagnostic belongs.
        print(f"[traceability] RED - {exc}")
        return 1
    except UnparseableTestError as exc:
        # TR-7: a file that does not parse contributes no claims, which would
        # otherwise surface as a spurious traceability failure elsewhere.
        print(f"[traceability] RED - unparseable test file: {exc}")
        return 1
    covered = total - len(orphans)

    if orphans:
        print(f"[traceability] RED - {covered}/{total} requirements verified")
        for identifier in sorted(orphans, key=_sort_key):
            print(f"  {identifier} declared in specs/{orphans[identifier].name} "
                  "is referenced by no test")
        return 1

    print(f"[traceability] GREEN - {covered}/{total} requirements verified")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin CLI wrapper
    raise SystemExit(main())
