"""Executable form of SPEC-0017 (specs/0017-plane-separation.md).

Each test names the EARS requirement it encodes (SP-1 .. SP-4).
Beads: septa-160, septa-161.

The boundary is asserted against the REAL tree, not a fabricated one. ADR-0009's
P-6 section is the reason a fabricated import graph would be worthless here: the
only import graph that can violate this rule is the one this repository actually
has, and a synthetic one proves the scanner works rather than the boundary holds.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from septacore.planes import (
    CERTIFIER,
    KERNEL,
    ModuleImport,
    certifier_violations,
    module_names,
    unassigned_modules,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestTheBoundaryIsDeclared:
    """SP-2: every module belongs to exactly one set, declared as data."""

    def test_sp2_every_module_is_assigned(self) -> None:
        assert unassigned_modules(REPO_ROOT) == (), (
            "a module in neither set is a boundary nobody decided"
        )

    def test_sp2_the_sets_are_disjoint(self) -> None:
        assert not (set(CERTIFIER) & set(KERNEL))

    def test_sp2_the_declaration_matches_the_tree(self) -> None:
        """A set naming a module that no longer exists is a stale boundary."""
        present = set(module_names(REPO_ROOT))
        assert set(CERTIFIER) <= present, sorted(set(CERTIFIER) - present)
        assert set(KERNEL) <= present, sorted(set(KERNEL) - present)

    def test_sp2_an_unassigned_module_is_reported_not_ignored(
        self, tmp_path: Path
    ) -> None:
        pkg = tmp_path / "src" / "septacore"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "invented.py").write_text("", encoding="utf-8")
        assert "invented" in unassigned_modules(tmp_path)


class TestTheCertifierDoesNotImportTheKernel:
    """SP-1: the edge this specification exists to cut."""

    def test_sp1_this_repository_has_no_certifier_to_kernel_import(self) -> None:
        violations = certifier_violations(REPO_ROOT)
        assert violations == (), "\n".join(
            f"{v.module} imports {v.imports}" for v in violations
        )

    def test_sp1_a_module_scope_import_is_caught(self, tmp_path: Path) -> None:
        pkg = self._tree(tmp_path, "from septacore.agents.triage import TriageAgent\n")
        found = certifier_violations(tmp_path)
        assert ModuleImport("figures", "agents.triage") in found, found
        assert pkg.exists()

    def test_sp1_an_import_inside_a_function_is_caught(self, tmp_path: Path) -> None:
        """The real edge was exactly this shape: a deferred import inside
        `_system_prompt_ceiling`, invisible to a module-header scan."""
        self._tree(tmp_path, (
            "def ceiling() -> int:\n"
            "    from septacore.agents.triage import TriageAgent\n"
            "    return len(TriageAgent.__doc__ or '')\n"
        ))
        found = certifier_violations(tmp_path)
        assert ModuleImport("figures", "agents.triage") in found, found

    def test_sp1_a_plain_import_statement_is_caught(self, tmp_path: Path) -> None:
        self._tree(tmp_path, "import septacore.strategies\n")
        found = certifier_violations(tmp_path)
        assert ModuleImport("figures", "strategies") in found, found

    def test_sp1_the_kernel_may_still_import_the_certifier(
        self, tmp_path: Path
    ) -> None:
        """SP-1 is one-directional. The other edge is SP-2 territory and is
        deliberately not cut yet (septa-161) -- the stage must not fail on it."""
        pkg = tmp_path / "src" / "septacore"
        (pkg / "agents").mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "agents" / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "agents" / "base.py").write_text(
            "from septacore.memory import CoreMemory\n", encoding="utf-8"
        )
        (pkg / "memory.py").write_text("", encoding="utf-8")
        assert certifier_violations(tmp_path) == ()

    @staticmethod
    def _tree(root: Path, figures_source: str) -> Path:
        pkg = root / "src" / "septacore"
        (pkg / "agents").mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "agents" / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "agents" / "triage.py").write_text("", encoding="utf-8")
        (pkg / "strategies.py").write_text("", encoding="utf-8")
        (pkg / "figures.py").write_text(figures_source, encoding="utf-8")
        return pkg


class TestTheCertifierRunsWithoutTheKernel:
    """SP-3: the verdict does not depend on the kernel being importable."""

    def test_sp3_every_gate_command_imports_only_certifier_modules(self) -> None:
        """Each built-in step is `python -m <module>`; none may be kernel."""
        from septacore.gate import builtin_steps

        for step in builtin_steps(REPO_ROOT):
            argv = step.argv
            if len(argv) >= 3 and argv[1] == "-m":
                name = argv[2].removeprefix("septacore.")
                assert name not in KERNEL, f"{step.name} runs kernel module {name}"

    def test_sp3_certifier_modules_import_with_the_kernel_blocked(self) -> None:
        """The decisive one: import every certifier module in a subprocess
        where the kernel is unimportable, and require them all to load."""
        names = sorted(CERTIFIER)
        lines = [
            'import sys',
            'class Blocked:',
            '    def find_module(self, name, path=None):',
            "        if name.startswith('septacore.agents') "
            "or name == 'septacore.strategies':",
            "            raise ImportError('kernel absent (SP-3)')",
            '        return None',
            'sys.meta_path.insert(0, Blocked())',
            'import importlib',
            f'for m in {names!r}:',
            "    importlib.import_module('septacore.' + m)",
            "print('ok')",
        ]
        blocker = chr(10).join(lines)
        result = subprocess.run(
            [sys.executable, "-c", blocker],
            capture_output=True, text=True, cwd=REPO_ROOT, timeout=120,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ok" in result.stdout


class TestAFigureWithNoProducer:
    """SP-4: an absent producer is reported, and does not go stale or RED."""

    def test_sp4_a_kernel_backed_figure_reports_producer_absent(self) -> None:
        from septacore.figures import ABSENT_PRODUCERS, Figures

        computed = {f.key for f, _ in Figures(root=REPO_ROOT).rows()}
        absent = {key for key, _ in ABSENT_PRODUCERS}
        assert "system_prompt.ceiling" in absent, (
            "a figure whose producer lives in the kernel is declared absent"
        )
        assert "system_prompt.ceiling" not in computed, (
            "and it must not be published as a value by the certifier"
        )

    def test_sp4_an_absent_key_still_resolves_a_citation(self) -> None:
        """Four documents cite it. Deleting the key would take FG-9 RED on
        every one of them, which is a broken document rather than an honest
        absence."""
        from septacore.figures import Figures

        assert Figures(root=REPO_ROOT).dangling_citations() == []

    def test_sp4_the_absent_key_is_rendered_with_its_reason(self) -> None:
        from septacore.figures import Figures

        rendered = Figures(root=REPO_ROOT).render()
        assert "## Keys with no producer here" in rendered
        assert "system_prompt.ceiling" in rendered

    def test_sp4_the_figures_stage_is_green_without_it(self) -> None:
        from septacore.figures import main

        assert main(["--check", "--root", str(REPO_ROOT)]) == 0
