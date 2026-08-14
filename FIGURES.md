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
| `specs` | numbered specifications | 14 | count | `specs/[0-9]*.md` |
| `adrs` | architecture decision records | 9 | count | `specs/adr/[0-9]*.md` |
| `plateau.criteria` | plateau criteria declared | 12 | count | table rows opening `**P-N**` in specs/adr/0009-the-plateau.md |
| `plateau.holding` | plateau criteria not marked false | 11 | count | the same rows, minus those marked ❌ in specs/adr/0009-the-plateau.md |
| `gate.builtin_steps` | steps a repository that declared nothing gets | 7 | count | `len(septacore.gate.builtin_steps(root))` |
| `gate.exit_codes` | values in the gate's exit contract | 4 | count | distinct DG-7 exit constants in `septacore.gate` |
| `traceability.verified` | declared requirements an executing test names | 160 | count | `python -m septacore.traceability` |
| `traceability.declared` | EARS requirements declared in specs/ | 160 | count | `python -m septacore.traceability` |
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
| `src.lines` | source lines under src/septacore | 3922 | lines | `*.py` under `src/septacore`, `__pycache__` excluded |
| `tests.lines` | source lines under tests | 4958 | lines | `*.py` under `tests`, `__pycache__` excluded |
| `climatenews.gate-overhead.readings` | recorded readings of gate-overhead on `climatenews` | 2 | count | rows in `specs/readings.jsonl` |
| `climatenews.steps-run.readings` | recorded readings of steps-run on `climatenews` | 1 | count | rows in `specs/readings.jsonl` |
| `council.gate-overhead.readings` | recorded readings of gate-overhead on `council` | 3 | count | rows in `specs/readings.jsonl` |
| `council.steps-run.readings` | recorded readings of steps-run on `council` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.injected-chars.readings` | recorded readings of injected-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.output-contract-chars.readings` | recorded readings of output-contract-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.payload-chars.readings` | recorded readings of payload-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.payload-constant.readings` | recorded readings of payload-constant on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.system-prompt-chars.readings` | recorded readings of system-prompt-chars on `septacore` | 1 | count | rows in `specs/readings.jsonl` |
| `septacore.traceability.readings` | recorded readings of traceability on `septacore` | 1 | count | rows in `specs/readings.jsonl` |

## Readings

Measurements of a past state, another repository, or a retired catalog (FG-5).
**Never recomputed and never corrected** -- a reading edited to agree with
today is destroyed evidence. Recorded in `specs/readings.jsonl`.

| Subject | Quantity | Value | Unit | Date | Source |
| :--- | :--- | ---: | :--- | :--- | :--- |
| `climatenews` | gate-overhead | 461 | ms | 2026-08-13 | ADR-0009 P-7 capstone run |
| `climatenews` | gate-overhead | 199 | ms | 2026-08-13 | ADR-0009 re-verification after the five merges #46-#50 |
| `climatenews` | steps-run | 2 | steps | 2026-08-13 | ADR-0009 P-7 capstone table: 2 of 2 applicable steps ran, GREEN |
| `council` | gate-overhead | 421 | ms | 2026-08-13 | ADR-0009 P-7 capstone run, before septa-124 collapsed the per-step census loop |
| `council` | gate-overhead | 166 | ms | 2026-08-13 | ADR-0009 P-7 table, after septa-124 |
| `council` | gate-overhead | 211 | ms | 2026-08-13 | ADR-0009 re-verification after the five merges #46-#50 |
| `council` | steps-run | 11 | steps | 2026-08-13 | ADR-0009 P-7 capstone table: 11 of 11 applicable steps ran, GREEN |
| `septacore` | injected-chars | 10080 | chars | 2026-08-13 | system prompt plus payload in a detached worktree at commit 4df24cc |
| `septacore` | output-contract-chars | 158 | chars | 2026-08-13 | len(describe_type(TaskPlan)) in a detached worktree at commit 4df24cc, before PS-19 |
| `septacore` | payload-chars | 1818 | chars | 2026-08-13 | render_payload in a detached worktree at commit 4df24cc, from the root C:\Users\35845\SeptaCore |
| `septacore` | payload-constant | 1791 | chars | 2026-08-14 | len(render_payload) for TriageAgent.plan_task on septa-32 minus len(json.dumps(str(repo_root))) plus 2, rendered by the ADR-0007 section-3 snippet in a detached worktree at commit 4df24cc; a constant of one method against one bead, not of the harness |
| `septacore` | system-prompt-chars | 8262 | chars | 2026-08-13 | render_system_prompt in a detached worktree at commit 4df24cc, TriageAgent.plan_task on septa-32 |
| `septacore` | traceability | 144/144 | requirements | 2026-08-13 | python -m septacore.traceability in a detached worktree at commit 4df24cc |
