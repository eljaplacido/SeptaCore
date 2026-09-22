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

Prose cites rather than restates. The two forms are read by the gate, which
fails on a citation neither table below defines (FG-9):

- a figure, by key, in square brackets after the word `figure` and a colon;
- a reading, likewise after `reading`, as `subject/quantity@YYYY-MM-DD`.

## Figures

Recomputed from this tree on every gate run.

| Key | Quantity | Value | Unit | Producer |
| :--- | :--- | ---: | :--- | :--- |
| `articles` | constitutional articles | 10 | count | `^## Article` in AGENTS.md |
| `specs` | numbered specifications | 16 | count | `specs/[0-9]*.md` |
| `adrs` | architecture decision records | 9 | count | `specs/adr/[0-9]*.md` |
| `plateau.criteria` | plateau criteria declared | 12 | count | table rows opening `**P-N**` in specs/adr/0009-the-plateau.md |
| `plateau.holding` | plateau criteria not marked false | 11 | count | the same rows, minus those marked ❌ in specs/adr/0009-the-plateau.md |
| `gate.builtin_steps` | steps a repository that declared nothing gets | 9 | count | `len(septacore.gate.builtin_steps(root))` |
| `gate.exit_codes` | values in the gate's exit contract | 4 | count | distinct DG-7 exit constants in `septacore.gate` |
| `traceability.verified` | declared requirements an executing test names | 185 | count | `python -m septacore.traceability` |
| `traceability.declared` | EARS requirements declared in specs/ | 185 | count | `python -m septacore.traceability` |
| `mutation.mutants` | mutants in the honesty catalog | 18 | count | `len(septacore.mutation.CATALOG)` |
| `mutation.honesty_rules` | gate honesty rules the catalog is measured against | 34 | count | DG-/GT- requirements reachable from specs/ |
| `mutation.rules_without_mutant` | honesty rules carrying no mutant | 18 | count | `_declared_requirements(root) - covered_requirements(CATALOG)` |
| `repomap.cap` | character cap on llms.txt | 4000 | chars | `septacore.repomap.MAX_CHARS` |
| `repomap.chars` | rendered length of llms.txt | 3344 | chars | `len(RepoMap(root).render())` |
| `memory.cap.memory_md` | character cap on MEMORY.md | 4000 | chars | `septacore.memory.MANIFEST_CAPS` |
| `memory.cap.user_md` | character cap on USER.md | 2000 | chars | `septacore.memory.MANIFEST_CAPS` |
| `core_memory.ceiling` | largest core-memory block that can render | 6056 | chars | the caps plus their section headers and joins |
| `strategies.coerce_lines` | source lines in `strategies._coerce` | 80 | lines | `len(inspect.getsource(_coerce).splitlines())` |
| `src.lines` | source lines under src/septacore | 5490 | lines | `*.py` under `src/septacore`, `__pycache__` excluded |
| `tests.lines` | source lines under tests | 6731 | lines | `*.py` under `tests`, `__pycache__` excluded |
| `climatenews.gate-overhead.readings` | recorded readings of gate-overhead on `climatenews` | 2 | count | rows in `specs/readings.jsonl` |
| `climatenews.steps-run.readings` | recorded readings of steps-run on `climatenews` | 1 | count | rows in `specs/readings.jsonl` |
| `council.gate-overhead.readings` | recorded readings of gate-overhead on `council` | 3 | count | rows in `specs/readings.jsonl` |
| `council.steps-run.readings` | recorded readings of steps-run on `council` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.beads-closed.readings` | recorded readings of beads-closed on `septacore` | 2 | count | rows in `specs/readings.jsonl` |
| `septacore.beads-total.readings` | recorded readings of beads-total on `septacore` | 2 | count | rows in `specs/readings.jsonl` |
| `septacore.injected-chars.readings` | recorded readings of injected-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.output-contract-chars.readings` | recorded readings of output-contract-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.payload-chars.readings` | recorded readings of payload-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.payload-constant.readings` | recorded readings of payload-constant on `septacore` | 3 | count | rows in `specs/readings.jsonl` |
| `septacore.system-prompt-chars.readings` | recorded readings of system-prompt-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.traceability.readings` | recorded readings of traceability on `septacore` | 1 | count | rows in `specs/readings.jsonl` |

## Keys with no producer here

SP-4 (SPEC-0017). These keys are **defined and citable** and carry no
value, because computing them would require the certifier to import the
kernel -- the dependency SP-1 exists to forbid. Deleting them instead
would take FG-9 RED on every document that cites them, which is a broken
document rather than an honest absence.

| Key | Why there is no value |
| :--- | :--- |
| `system_prompt.ceiling` | producer lives in the kernel (`getdoc(TriageAgent)`); the certifier cannot compute it without importing what SP-1 forbids |

## Readings

Measurements of a past state, another repository, or a retired catalog (FG-5).
**Never recomputed and never corrected** -- a reading edited to agree with
today is destroyed evidence. Recorded in `specs/readings.jsonl`, which the
gate compares against its own committed history on every run: a row that was
recorded once and is absent or altered now takes the gate RED (FG-13).

A row is retired only by a later row that names what it retires and why, so
the retired row stays here and stays counted. **Superseded** below names the
row that replaced this one; a citation must resolve to exactly one row that
nothing supersedes (FG-14).

| Subject | Quantity | Value | Unit | Date | Source | Superseded |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- |
| `climatenews` | gate-overhead | 461 | ms | 2026-08-13 | ADR-0009 P-7 capstone run | -- |
| `climatenews` | gate-overhead | 199 | ms | 2026-08-13 | ADR-0009 re-verification after the five merges #46-#50 | -- |
| `climatenews` | steps-run | 2 | steps | 2026-08-13 | ADR-0009 P-7 capstone table: 2 of 2 applicable steps ran, GREEN | -- |
| `council` | gate-overhead | 421 | ms | 2026-08-13 | ADR-0009 P-7 capstone run, before septa-124 collapsed the per-step census loop | -- |
| `council` | gate-overhead | 166 | ms | 2026-08-13 | ADR-0009 P-7 table, after septa-124 | -- |
| `council` | gate-overhead | 211 | ms | 2026-08-13 | ADR-0009 re-verification after the five merges #46-#50 | -- |
| `council` | steps-run | 11 | steps | 2026-08-13 | ADR-0009 P-7 capstone table: 11 of 11 applicable steps ran, GREEN | -- |
| `septacore` | beads-closed | 80 | beads | 2026-08-14 | python -m septacore.beads list in the working tree | yes |
| `septacore` | beads-closed | withdrawn | beads | 2026-08-14 | withdrawn as a reading, not deleted. Recompute instead: python -m septacore.beads list | -- (supersedes 2026-08-14 rows: recomputable from this tree, so FG-5 makes it a figure and it was misfiled as a reading the day it was written. A rebase deleted the row outright; it is restored above and withdrawn here, because deleting a row is never how this file changes (FG-13)) |
| `septacore` | beads-total | 142 | beads | 2026-08-14 | python -m septacore.beads list in the working tree | yes |
| `septacore` | beads-total | withdrawn | beads | 2026-08-14 | withdrawn as a reading, not deleted. Recompute instead: python -m septacore.beads list | -- (supersedes 2026-08-14 rows: recomputable from this tree, so FG-5 makes it a figure and it was misfiled as a reading the day it was written. A rebase deleted the row outright; it is restored above and withdrawn here, because deleting a row is never how this file changes (FG-13)) |
| `septacore` | injected-chars | 10080 | chars | 2026-08-13 | system prompt plus payload in a detached worktree at commit 4df24cc | -- |
| `septacore` | output-contract-chars | 158 | chars | 2026-08-13 | len(describe_type(TaskPlan)) in a detached worktree at commit 4df24cc, before PS-19 | -- |
| `septacore` | payload-chars | 1818 | chars | 2026-08-13 | render_payload in a detached worktree at commit 4df24cc, from the root C:\Users\35845\SeptaCore | -- |
| `septacore` | payload-constant | 1791 | chars | 2026-08-14 | len(render_payload) for TriageAgent.plan_task on septa-32 minus len(json.dumps(str(repo_root))) plus 2, rendered by the ADR-0007 section-3 snippet in a detached worktree at commit 4df24cc; a constant of one method against one bead, not of the harness | yes |
| `septacore` | payload-constant | 1811 | chars | 2026-08-14 | len(render_payload) for TriageAgent.plan_task on septa-32, minus len(json.dumps(str(repo_root))) plus 2; a constant of one method against one bead, not of the harness | yes |
| `septacore` | payload-constant | 1791 | chars | 2026-08-14 | rendered at commit 4df24cc in a detached worktree on 2026-08-14 and printed 1791 (payload 1925 minus 136 escaped-path chars plus 2). Recipe, pinned: git worktree add --detach $D 4df24cc && python -c 'import json,sys;sys.path.insert(0,"$D/src");from pathlib import Path;from septacore.agents.triage import TriageAgent;from septacore.beads import BeadsLedger;from septacore.memory import CoreMemory;from septacore.repomap import RepoMap;from septacore.strategies import PiStrategy;r=Path("$D").resolve();b=next(x for x in BeadsLedger(path=r/".beads"/"issues.jsonl").ready() if x.id=="septa-32");a=TriageAgent(repo_root=r,core_memory=CoreMemory(root=r),repo_map=RepoMap(root=r));print(len(PiStrategy(repo_root=r).render_payload(a._compile_call(type(a).plan_task,{"bead":b})))-len(json.dumps(str(r)))+2)' | -- (supersedes 2026-08-14 rows: both earlier rows are unreproducible: 1811 was taken from an unpinned working tree and never says which, and the 1791 row beneath it was written by a rebase that EDITED the 1811 row in place rather than appending. The value 1791 is right and the method was not, so the value is re-recorded here with a command pinned to a commit. 1811 is not false of nothing: it is exactly K at b76881c and d804243, two commits of the stack this row lands on, and K is 2166 at the tip) |
| `septacore` | system-prompt-chars | 8262 | chars | 2026-08-13 | render_system_prompt in a detached worktree at commit 4df24cc, TriageAgent.plan_task on septa-32 | -- |
| `septacore` | traceability | 144/144 | requirements | 2026-08-13 | python -m septacore.traceability in a detached worktree at commit 4df24cc | -- |
