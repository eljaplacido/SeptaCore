# SeptaCore figures

**Generated. Do not edit by hand.** Every value below is the return of a
callable in `src/septacore/figures.py`; `python -m septacore.figures --write` writes this
file and the gate regenerates it and compares byte for byte on every run
(SPEC-0015, FG-3). Hand-editing a value here is the defect this file exists
to make impossible.

**Scope, stated in the negative.** This file warrants nothing about any number
that is not a row below. It is not a census of every number in this repository
and it never becomes one: the table is hand-written, so a quantity nobody
thought to add is unprotected. A bolded completeness warranty over a table that
was true of eight of its eleven rows is one of the seven defects that produced
this mechanism (FG-4).

## Figures

Recomputed from this tree on every gate run.

| Key | Quantity | Value | Unit | Producer |
| :--- | :--- | ---: | :--- | :--- |
| `articles` | constitutional articles | 10 | count | `^## Article` in AGENTS.md |
| `specs` | numbered specifications | 14 | count | `specs/[0-9]*.md` |
| `adrs` | architecture decision records | 9 | count | `specs/adr/[0-9]*.md` |
| `plateau.criteria` | plateau criteria declared | 12 | count | table rows opening `**P-N**` in specs/adr/0009-the-plateau.md |
| `plateau.holding` | plateau criteria not marked false | 12 | count | the same rows, minus those marked ❌ in specs/adr/0009-the-plateau.md |
| `gate.builtin_steps` | steps a repository that declared nothing gets | 7 | count | `len(septacore.gate.builtin_steps(root))` |
| `gate.exit_codes` | values in the gate's exit contract | 4 | count | distinct DG-7 exit constants in `septacore.gate` |
| `traceability.verified` | declared requirements an executing test names | 153 | count | `python -m septacore.traceability` |
| `traceability.declared` | EARS requirements declared in specs/ | 153 | count | `python -m septacore.traceability` |
| `mutation.mutants` | mutants in the honesty catalog | 16 | count | `len(septacore.mutation.CATALOG)` |
| `mutation.honesty_rules` | gate honesty rules the catalog is measured against | 32 | count | DG-/GT- requirements reachable from specs/ |
| `mutation.rules_without_mutant` | honesty rules carrying no mutant | 18 | count | `_declared_requirements(root) - covered_requirements(CATALOG)` |
| `repomap.cap` | character cap on llms.txt | 4000 | chars | `septacore.repomap.MAX_CHARS` |
| `repomap.chars` | rendered length of llms.txt | 3062 | chars | `len(RepoMap(root).render())` |
| `memory.cap.memory_md` | character cap on MEMORY.md | 4000 | chars | `septacore.memory.MANIFEST_CAPS` |
| `memory.cap.user_md` | character cap on USER.md | 2000 | chars | `septacore.memory.MANIFEST_CAPS` |
| `core_memory.ceiling` | largest core-memory block that can render | 6056 | chars | the caps plus their section headers and joins |
| `system_prompt.ceiling` | largest system prompt that can be injected | 10477 | chars | `len(getdoc(TriageAgent)) + 2 + core_memory.ceiling + 2 + repomap.cap` |
| `strategies.coerce_lines` | source lines in `strategies._coerce` | 25 | lines | `len(inspect.getsource(_coerce).splitlines())` |
| `src.lines` | source lines under src/septacore | 3671 | lines | `*.py` under `src/septacore`, `__pycache__` excluded |
| `tests.lines` | source lines under tests | 4710 | lines | `*.py` under `tests`, `__pycache__` excluded |
