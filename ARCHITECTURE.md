# SeptaCore Architecture — Live Plane Status

The blueprint (`docs/history/Agentic Development Harness Blueprint.md`) is the original
aspiration and is kept unedited as the historical input. **This document is
what is actually true**, and it is the one to trust where the two disagree.

Every row carries evidence or says it has none. A plane with no measurement
is marked as such rather than described in the present tense — that failure
mode has already cost this project twice (ADR-0005, ADR-0006).

**Governing principle: operational robustness, not architectural ambition.**
A plane activates on measured friction and is removed on measured absence of
benefit. Four capabilities were cancelled today on evidence; one was added.

---

## Counts, and the commands that produce them

**This table has had its readings column deleted, and the deletion is the
point.** It is the index of every **live** count this repository publishes — the
quantities recomputable from the present tree — and `README.md` points at it
rather than restating anything. It is *not* an index of every number on this
page, and it never was: category 5 below names what it leaves out. Marking the
gap is the difference between an index and a warranty.

Three consecutive revisions of this document corrected a stale figure and
introduced a fresh stale figure inside the correction. The 2026-08-12 revision
claimed 8 articles, 9 specs, 74 requirements and 138 tests while the gate that
day printed 10, 13, 142 and 307. The 2026-08-13 correction of *that* published
142 and 307 again, one day after both had moved. The revision after it published
153 requirements and 365 tests, which were true for part of an afternoon.

**That is no longer the whole story, and the change is the point of SPEC-0015.**
The gate still does not rewrite prose and never will. What it now does is
regenerate [`FIGURES.md`](FIGURES.md) from live producers and compare it byte for
byte on every run — the RM-6 contract that has kept `llms.txt` true since the day
it was written, generalised from one artifact to a declared table of quantities.
A count with a row there is checked; prose cites the key instead of restating the
value, and a citation of a key that does not exist takes the gate RED.

The rows below that now have a producer are marked ✅. The rest still have no
mechanism keeping them true, and `FIGURES.md` states that limit in the negative
rather than letting its own existence imply coverage it does not have. Run the
command you need:

| Count | Command | Producer |
| :--- | :--- | :--- |
| constitutional articles | `grep -c '^## Article' AGENTS.md` | ✅ `articles` |
| numbered specs | `ls specs/[0-9]*.md \| wc -l` | ✅ `specs` |
| ADRs | `ls specs/adr/[0-9]*.md \| wc -l` | ✅ `adrs` |
| plateau criteria, and how many hold | `grep -cE '^\\| \*\*P-[0-9]+\*\*' specs/adr/0009-the-plateau.md` | ✅ `plateau.criteria`, `plateau.holding` |
| requirements verified / declared | `python -m septacore.traceability` — a gate stage; names every requirement with no test | ✅ `traceability.verified`, `traceability.declared` |
| built-in gate steps, and the exit contract | `septacore.gate.builtin_steps` | ✅ `gate.builtin_steps`, `gate.exit_codes` |
| requirements per spec | `Counter(p.name for p in Traceability(root=…).requirements().values())` — the one-liner is in README §4. **No stage computes this** | — |
| source lines | `find src/septacore -name '*.py' -not -path '*__pycache__*' \| xargs wc -l` | ✅ `src.lines` |
| test lines | `find tests -name '*.py' -not -path '*__pycache__*' \| xargs wc -l` | ✅ `tests.lines` |
| tests, passed and skipped | `python -m pytest` | — running the suite is the only producer, and a stage may not run it |
| runtime dependencies | `dependencies` in `pyproject.toml` | — |
| ledger totals, open priorities, any p0 | `python -m septacore.beads list` | — deliberately not a figure: the ledger moves several times a session, and a stage that goes RED on `beads close` is a stage that gets deleted. Published bead counts are dated readings instead |
| merged PRs | `git log master --format=%s \| grep -cE '\(#[0-9]+\)$'` | — |
| mutants, honesty rules, and the rules with no mutant | `python -m septacore.mutation` | ✅ `mutation.mutants`, `mutation.honesty_rules`, `mutation.rules_without_mutant` — the **score** still needs the run |
| census walk of this tree | `os.walk` pruned by `septacore.gate.IGNORED_DIRS` — the snippet is in README §7 | — |
| repository map size against its cap | `python -m septacore.repomap --check` | ✅ `repomap.chars`, `repomap.cap` |
| core-memory caps and the system-prompt ceiling | `septacore.memory.MANIFEST_CAPS`, `septacore.repomap.MAX_CHARS` | ✅ `memory.cap.*`, `core_memory.ceiling`, `system_prompt.ceiling` |
| language census | the `languages present` line `python scripts/check.py` ends with | — |
| per-call injection, both strings | the snippet in [ADR-0007 §3](specs/adr/0007-antifragility-security-and-context.md) | — path- and bead-dependent; recorded as dated readings |

One count is **absent from that table on purpose**: a **raw `os.walk`** of this
repository, which was published here and in the README until it was deleted. It
counts `.venv` and `.git`, so the overwhelming majority of it describes the
developer's machine, and two walks minutes apart during one review disagreed
with each other. The pruned walk is the only one the census is charged for and
the only one listed above.

The last row is in the table but is a snippet rather than a count, because the
per-call injection budget **has no constant to publish at all** — see the
Plane 3 row below.

Where anything further down this page carries a number, it is one of **five**
things — and the fifth is why the sentence that stood here was false. It read
*"one of four things, and nothing else"*, on a page that also carries the 61.2%
routing result, the 0.9–1.4% compressible share, the 24.5% mutation score and
the merged-PR counts, none of which is any of the four (`septa-151`). The
categories:

1. a citation of a `FIGURES.md` key, checked by the gate;
2. a requirement-id range, readable off the spec it cites;
3. a dated reading recorded in [`specs/readings.jsonl`](specs/readings.jsonl)
   with its source — which the gate now also compares against its own committed
   history, so a reading cannot be deleted or edited to agree with today (FG-13);
4. a figure pinned to a named commit, reproducible by checking that commit out;
5. **a historical measurement — a cancelled experiment, a past run, or a number
   this document itself once got wrong — reported where it was taken and checked
   by nothing.** Every result that killed Plane 4 and Plane 5-transport is in
   this class, as is the record of this page's own drift. They stay because
   deleting the evidence that cancelled a capability would leave the
   cancellation unsupported. They are *named* here rather than covered by a
   warranty, because that is the difference between a record and a claim.

---

## The seven planes

| Plane | Status | Evidence |
| :--- | :--- | :--- |
| **1 — Specification** | **Built (back half)** | [figure: articles](FIGURES.md) constitutional articles, [figure: adrs](FIGURES.md) ADRs, one EARS spec per subsystem, traceability enforced by the gate as a blocking stage |
| **1 — Specification (front half)** | **Absent, next** | Intake and the intent→waves compiler; ADR-0006 forks them (septa-57, septa-60). Deferred past the plateau by ADR-0009 |
| **2 — Execution** | **Partial** | NOOA kernel specified (SPEC-0009, KN-1..KN-11 — the previous revision said `KN-1..KN-9`, two short of what the spec declares) and pinned; 1 agent class, 1 generative method, 1 inference seam; 3 skills with an integrity gate. No implementing agent. |
| **3 — Memory (Level 1)** | **Built** | `MEMORY.md`/`USER.md` capped *and* floored (CM-7); `llms.txt` regenerate-and-compare (RM-6). **The per-call injection budget is not a constant and no figure for it is published**: the system prompt moves whenever `MEMORY.md`, `USER.md` or `llms.txt` changes, and the payload moves with the *repository path*, since the agent-state block serializes `repo_root` — its invariant is `K + len(json.dumps(str(repo_root))) - 2` chars, and `K` is a constant of one method against one bead ([reading: septacore/payload-constant@2026-08-14](FIGURES.md)), not of the harness. The system prompt *does* have a structural ceiling the gate recomputes: [figure: system_prompt.ceiling](FIGURES.md) chars. Render both with the snippet in ADR-0007 §3; it invokes no model |
| **3 — Memory (Level 2)** | **Seam declared but broken** | ADR-0002 names `history/` as the episodic seam; `history/*` is gitignored, so only `.gitkeep` and `README.md` are tracked and a clone inherits no decision history (septa-41) |
| **3 — Memory (Level 3/4)** | **Absent, no trigger fired** | Hybrid dense+BM25+graph retrieval. Unjustified at this repository's size — see the `wc -l` rows in the table above |
| **4 — Epistemic routing** | **Rejected on evidence** | Model routing measured 61.2% vs a 44.9% baseline; Complex recall 11.8%, Chaotic 0%; escalation fired 2/87, both false positives (ADR-0005) |
| **5 — Context transport** | **Not justified** | Compression measured 0.9–1.4% compressible share (n=93) plus a contract-corrupting incident. Rust pre-commitment withdrawn (ADR-0005). |
| **5 — Trust / policy** | **Seam exists, unforked** | ADR-0004 called it "the one genuine gap"; it exists in Python in `solutionfactory` (`policy/dsl.py`, `planner/guardian.py`) and in CARF (Guardian + CSL-Core + OPA). Rego withdrawn (ADR-0006). |
| **6 — Evaluation** | **Built, self-verifying, and mutation-checked** | ONE gate reached three ways (SPEC-0012, DG-1..DG-25) with a [figure: gate.exit_codes](FIGURES.md)-value exit contract; a zero denominator reports NOT MEASURED; a guess that partly fits is never GREEN; steps run under the *governed* project's interpreter; nothing crashes on the tree under test; `--dry-run` inspects without executing; every mutant in the catalog dies, over [figure: mutation.honesty_rules](FIGURES.md) honesty rules of which [figure: mutation.rules_without_mutant](FIGURES.md) carry no mutant (SPEC-0008, `python -m septacore.mutation`). Published figures are themselves regenerate-and-compare (SPEC-0015, FG-1..FG-12), so a stale number in this document is now a RED stage rather than a reader's problem. Harness overhead is **reported on every run** — `septacore check` ends with the `harness overhead` line, which is where to read it rather than here, because on a tree this small consecutive runs differ by a factor of two. It is **not bounded**: the 500 ms ceiling is false on real repositories, and the suite assertion meant to police it walks a fabricated tree it has never come near failing on, so ADR-0009 P-6 is withdrawn rather than repaired (septa-129/130) |
| **6 — Adoption** | **Built** | `septacore init` (SPEC-0013): reads a great deal, writes one file, refuses rather than guess. Proven on two foreign projects |
| **7 — Supervised recursive refinement** | **Absent, doubly blocked** | Presupposes Plane 3 Level 2 and Plane 5 policy, neither of which exists |

---

## What the evidence killed, and what it kept

Four capabilities were removed from the roadmap on measurement, not opinion:

| Removed | Measurement |
| :--- | :--- |
| Cynefin **model** routing | 61.2% vs 44.9% baseline; Chaotic 0% |
| Rust for compression | 0.9–1.4% compressible share, n=93 |
| Rego for policy | Already implemented in Python, twice |
| Planning as a quality lever | Null three independent ways; +35.9s, p=0.0005, $0.61 |

Three uses of Cynefin were **preserved**, because they are different
mechanisms from the one measured. The rule that survives is narrow and
general: *do not let a classifier's output be the final decision when the
classifier's accuracy is the decision's accuracy.*

- **Classifier as a prior to a learning router** — `routekit`'s bandit
  corrects a weak prior from recorded outcomes. Never measured here.
- **Artifact selection and refusal** — `solutionfactory`. Human in the loop,
  no model spend rides on the label.
- **Query→engine routing** — CARF routes a decision query to rule lookup,
  causal inference, Bayesian estimation, a circuit breaker, or a human. This
  is not model selection and the 61.2% result does not apply to it.

### CARF, semantic layer, and causal inference

The epistemic goals — traceability, transparency, uncertainty
quantification — are worth having and are **not** what was measured negative.
What must not happen is paying for them in the daily coding loop.

The boundary that keeps both: **these belong to the decision plane, not the
edit plane.** A causal engine answering "what breaks if this API changes" is
valuable before a large refactor and worthless before a one-line fix. A
semantic graph is valuable across a few thousand tracked files and pure overhead
across a hundred. (This sentence used to name both counts; the smaller was this
repository's `git ls-files` total, and it was stale — run
`git ls-files | wc -l` for the current one.)

They therefore activate per *task class*, never per keystroke, and only on
measured friction: a refactor whose blast radius was mis-predicted, or a
retrieval that a lexical search could not satisfy. Until then the repository
map (RM-1..RM-10 — this said `RM-1..RM-8` until 2026-08-13, the same two-short
error the Plane 2 row carried for `KN`) is the whole semantic layer. Its size
against its cap is not published here: it changes whenever the tree changes,
which is the entire point of a regenerate-and-compare stage.
`python -m septacore.repomap --check` prints both.

---

## Evolution steps

| Level | Trigger | State |
| :--- | :--- | :--- |
| **0 — Scratch** | — | Passed |
| **1 — Solo project** | Persistent lifecycle | **Current.** Constitution, specs, ADRs, deterministic gate, CI, bounded memory, working generative loop |
| **1.5 — Portable** | Governing a second repository | **Reached 2026-08-12.** [figure: plateau.holding](FIGURES.md) of ADR-0009's [figure: plateau.criteria](FIGURES.md) criteria hold — **P-6 is false and withdrawn** (septa-129/130); `council` [reading: council/steps-run@2026-08-13](FIGURES.md) of 11 and `climatenews` [reading: climatenews/steps-run@2026-08-13](FIGURES.md) of 2, both GREEN, each wrapping its own gate |
| **2 — Growing** | Measured context rot, cross-domain maintenance | Not fired. Episodic ledger blocked by a broken seam (septa-41) |
| **3 — Production** | Shared ownership, untrusted contributors, agent write credentials | Not fired. Mutation gate trigger *has* fired (septa-19) |
| **4 — Autonomous** | Long-horizon parallel workflows | Not fired |

**Promotion requires a search of prior work, not only of this repository.**
ADR-0005 exists because four triggers were settled by evidence that already
existed one directory away.

---

## What this project proved about itself

The repository is its own first dogfooding subject, and the record is
deliberately kept where it can embarrass the design.

- **26 pull requests merged in one day** (2026-08-11; 23 more the next day),
  every one through a protected branch with required checks, squash-only, and an
  Article III trail. Counted from
  `git log master --format='%ad|%s' --date=short`, matching `(#N)` subjects. The
  running total is not published — it is one merge from being wrong.
- **A 24.5% mutation score** behind a gate reporting 90 tests green and 55/55
  requirements verified. All 8 adversarially-confirmed gaps are closed; 29
  unverified survivors remain tracked (septa-23).
- **Three of six gate stages reported GREEN over nothing** — reachable only
  from outside this repository, and therefore invisible until the harness was
  pointed at somewhere else. Fixed as GT-6.
- **A p0 hang in every unattended call**: Pi blocks on an open stdin, so the
  harness worked interactively and hung in CI, cron, or any background job.
  Nine minutes with zero bytes; 48 seconds after the fix.
- **Documentation drifted where the gate could not compute.** Module names
  and requirement ids never drifted across twelve merges. Every drift found
  was in prose no stage reads — which is why skill integrity became a stage.
  **This document was itself an instance**: on 2026-08-12 it claimed 8 articles,
  9 specs, 74 requirements and 138 tests while the gate that day reported 10, 13,
  142 and 307, and the README pointed at it as the live status. Prose the gate
  cannot compute drifts, including prose about drift — and the 2026-08-13
  correction of that drift published 142 and 307 again, one day after both had
  moved. A stale number is not fixed by being restated in a paragraph about
  stale numbers.
- **One quantity, three numbers, and only one of them ever measured.** The
  per-call injection budget was published in five places at once: `8,258` in the
  README (exact, and since deleted), `5,877` in this document's Plane 3 row
  (also deleted), and `~6,200` in
  ADR-0007, in ADR-0008 six commits later, and in bead septa-66's provenance.
  Recomputed at `4df24cc` the system prompt is **8,262**. `5,877` was the true
  rendered length at `b3af1af`…`25ad8a4` and was already **1,109 chars stale on
  the day it was written** at `414b522`, where the truth was 6,986. `~6,200` was
  never true at any commit: it spliced a nine-commit-stale core-memory figure
  (3,325, last true at `25ad8a4`) onto a one-commit-stale map figure (2,462,
  from `76b84f1`) at `c7ba663`, where the truth was 7,153, and ADR-0008 copied it
  verbatim at `f4b1d5b` without recomputing, where the truth was 7,329. All five
  sat behind a green gate for the same reason the row above did — **nothing
  recomputes a published character count**, and the one number that stayed right
  stayed right by being recomputed by hand.

  *Re-derived on 2026-08-13, since a correction that is not itself recomputed is
  the defect it corrects.* Each commit was checked out into a detached
  `git worktree` and `render_system_prompt` rendered there: `25ad8a4` → 5,877
  (core 3,325, map 2,131), `76b84f1` → 7,074 (map 2,462), `414b522` → 6,986,
  `c7ba663` → 7,153, `f4b1d5b` → 7,329, `4df24cc` → 8,262. The commit distances
  come from `git rev-list --count`: `25ad8a4..c7ba663` = 9, `76b84f1..c7ba663`
  = 1, `c7ba663..f4b1d5b` = **6**. The previous revision of this bullet said
  "four commits", which had itself never been computed.

  **Every figure in this bullet is pinned to a commit, and that is the only
  reason it is still here.** Each is reproducible by checking that commit out and
  rendering; none of them claims to describe the tree you have. The point is made
  again by the working tree that wrote this paragraph: re-rendered there, with
  `llms.txt` a few hundred characters larger than at `4df24cc`, the system prompt
  is no longer 8,262. That is why the live rows above now carry the snippet
  instead of a number — the sixth published figure would have gone stale the same
  way, and the correction would have been the defect a seventh time.

### What pointing it at two foreign projects proved

The plateau (ADR-0009) was reached on 2026-08-12, and every defect below was
invisible from inside this repository:

- **Steps ran under the harness's interpreter**, not the governed project's,
  so a project with its own environment was verified against SeptaCore's
  dependency set while the report named the project.
- **GREEN from 1 of a project's 11 real gates.** Five built-ins skipped for
  reasons private to SeptaCore, and the verdict line said the project passed.
- **The gate crashed on `npm`** — `shutil.which` resolves `npm.CMD` through
  PATHEXT and `subprocess` cannot launch the bare name. PS-11 had taught that
  lesson for Pi; the gate had learned it for the guard and not for the launch.
- **Wrapping a four-value gate flattened it to RED**, destroying the exact
  contract DG-7 had been adopted from.
- **`AGENTS.md` convinced the harness it was installed** — an industry-standard
  filename carried by both target projects for other tools.
- **A test passed locally and failed on CI**, having passed by *coincidence*:
  on the developer machine PATH resolved the same interpreter the suite ran on.
- **A mutant that always reports zero overhead survived every assertion** —
  including the ones written an hour earlier for that exact defect.

### The anti-scatter mechanisms

This project's stated failure mode is scattering into documentation nobody
checks. Five mechanisms exist specifically to prevent it, and each is a gate
stage rather than an intention:

1. **Core memory is capped and floored** — it cannot grow unboundedly or vanish.
2. **The repository map is regenerated and compared** — it cannot drift.
3. **Every requirement must be claimed by a test's name or docstring** — a spec cannot be written and forgotten.
4. **Every skill must parse and its commands must resolve** — instructions cannot rot.
5. **A stage that measures nothing fails** — absence cannot masquerade as success.

The honest limit: **the gate anchors only what it can compute.** Prose is
still unanchored, and that is where every drift found today was hiding.
