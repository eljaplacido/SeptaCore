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


SKIP_MARKS = frozenset({"skip", "skipif"})

TestNode = ast.FunctionDef | ast.AsyncFunctionDef


def _attribute_path(node: ast.expr) -> list[str]:
    """`pytest.mark.skip` -> ['pytest', 'mark', 'skip']; unknown shapes -> []."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return []
    parts.append(node.id)
    return list(reversed(parts))


def _is_skip_mark(node: ast.expr) -> bool:
    """TR-10: `pytest.mark.skip`, or `pytest.mark.skipif(...)` applied."""
    if isinstance(node, ast.Call):
        node = node.func
    path = _attribute_path(node)
    return len(path) >= 2 and path[-2] == "mark" and path[-1] in SKIP_MARKS


def _skip_bindings(tree: ast.Module) -> frozenset[str]:
    """TR-12: every bare name this module binds to pytest's ``skip``.

    `from pytest import skip as bail` binds `bail`. Detection must follow the
    binding, because the spelling was never the property that mattered -- it was
    only the property that happened to be true of the forms already written.

    Attribute forms (`pytest.skip`, `pt.skip`) need no entry here: they are
    caught by the spelling rule in :func:`_is_skip_call`, which TR-12 keeps
    precisely so that adding resolution cannot subtract coverage.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "pytest":
            for alias in node.names:
                if alias.name == "skip":
                    names.add(alias.asname or alias.name)
    return frozenset(names)


def _is_skip_call(call: ast.Call, bindings: frozenset[str]) -> bool:
    """TR-10/TR-12: does this call disqualify the test that contains it?

    A union of two rules, and the union is the requirement. The spelling rule
    alone missed `as bail`; a resolution rule alone would stop refusing a call
    named `skip` that pytest never bound, which fails safe today and which
    septa-142 tracks separately.
    """
    path = _attribute_path(call.func)
    if path[-1:] == ["skip"]:
        return True
    return len(path) == 1 and path[0] in bindings


def _calls_skip(node: ast.AST, bindings: frozenset[str] = frozenset()) -> bool:
    """TR-10: a disqualifying skip call anywhere lexically inside the body.

    Lexical, not semantic. A skip reached through a helper or a fixture is
    invisible here; SPEC-0007 states that defeat mode rather than implying it.
    """
    for child in ast.walk(node):
        if isinstance(child, ast.Call) and _is_skip_call(child, bindings):
            return True
    return False


def _module_is_skipped(tree: ast.Module) -> bool:
    """TR-10/TR-11: nothing in this module can run.

    Two routes, and the second is the one septa-139 found. `pytestmark = ...`
    is an assignment; `pytest.skip(..., allow_module_level=True)` is an
    expression statement at module scope, which the assignment scan could never
    match. The keyword is not what decides it -- a bare module-scope skip call
    aborts the import too -- so position is the test, not the argument list.

    A skip nested inside a module-level `if` is deliberately not caught: that is
    a conditional skip, and TR-10 refuses the unconditional forms without
    evaluating conditions.
    """
    bindings = _skip_bindings(tree)
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            if _is_skip_call(node.value, bindings):
                return True
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "pytestmark"
            for target in node.targets
        ):
            continue
        values = node.value.elts if isinstance(node.value, ast.List) else [node.value]
        if any(_is_skip_mark(value) for value in values):
            return True
    return False


def _executes(node: TestNode, bindings: frozenset[str] = frozenset()) -> bool:
    """TR-10/TR-12: whether this test function can actually run.

    *bindings* are the names its module binds to pytest's ``skip``, so a call
    through a renamed import disqualifies the test as surely as the spelling.
    """
    return not (
        any(_is_skip_mark(decorator) for decorator in node.decorator_list)
        or _calls_skip(node, bindings)
    )


def _tests_in(node: ast.AST) -> list[TestNode]:
    return [
        child
        for child in ast.walk(node)
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
        and child.name.startswith("test")
    ]


def _claims_of(node: ast.ClassDef | TestNode) -> list[str]:
    claims = [node.name]
    docstring = ast.get_docstring(node)
    if docstring:
        claims.append(docstring)
    return claims


def _claims_in(tree: ast.Module) -> list[str]:
    """TR-2/TR-10: names and docstrings of EXECUTING test classes and functions.

    Deliberately excludes module docstrings, module constants and string
    literals: naming a requirement in a test's name or docstring is a claim
    of coverage, whereas incidental text is not.

    TR-10 narrows this further. A test that is skipped names a requirement
    without verifying it, and the two were previously indistinguishable: this
    module contained no concept of a skip while the gate reported 172/172
    verified and the same run reported 13 skipped. A test class contributes
    its claim only while at least one test it encloses can run.
    """
    if _module_is_skipped(tree):
        return []
    bindings = _skip_bindings(tree)
    # A skip mark on a class disables every test under it, so those functions
    # must not contribute their own claims either.
    disabled: set[int] = {
        id(test)
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        and any(_is_skip_mark(decorator) for decorator in node.decorator_list)
        for test in _tests_in(node)
    }
    claims: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if not node.name.startswith("Test"):
                continue
            live = [
                test
                for test in _tests_in(node)
                if id(test) not in disabled and _executes(test, bindings)
            ]
            if not live:
                continue
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("test"):
                continue
            if id(node) in disabled or not _executes(node, bindings):
                continue
        else:
            continue
        claims.extend(_claims_of(node))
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
