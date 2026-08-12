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

## The seven planes, as of 2026-08-12

| Plane | Status | Evidence |
| :--- | :--- | :--- |
| **1 — Specification** | **Built (back half)** | 10 constitutional articles, 13 specs, 142 EARS requirements, 9 ADRs, traceability enforced by the gate |
| **1 — Specification (front half)** | **Absent, next** | Intake and the intent→waves compiler; ADR-0006 forks them (septa-57, septa-60). Deferred past the plateau by ADR-0009 |
| **2 — Execution** | **Partial** | NOOA kernel specified (SPEC-0009, KN-1..KN-9) and pinned; 1 agent class, 1 generative method, 1 inference seam; 3 skills with an integrity gate. No implementing agent. |
| **3 — Memory (Level 1)** | **Built** | `MEMORY.md`/`USER.md` capped *and* floored (CM-7); `llms.txt` regenerate-and-compare (RM-6); measured injection 5,877 chars/call |
| **3 — Memory (Level 2)** | **Seam declared but broken** | ADR-0002 names `history/` as the episodic seam; `history/*` is gitignored, so 23 artifacts survive no clone (septa-41) |
| **3 — Memory (Level 3/4)** | **Absent, no trigger fired** | Hybrid dense+BM25+graph retrieval. Unjustified at 3.3k lines. |
| **4 — Epistemic routing** | **Rejected on evidence** | Model routing measured 61.2% vs a 44.9% baseline; Complex recall 11.8%, Chaotic 0%; escalation fired 2/87, both false positives (ADR-0005) |
| **5 — Context transport** | **Not justified** | Compression measured 0.9–1.4% compressible share (n=93) plus a contract-corrupting incident. Rust pre-commitment withdrawn (ADR-0005). |
| **5 — Trust / policy** | **Seam exists, unforked** | ADR-0004 called it "the one genuine gap"; it exists in Python in `solutionfactory` (`policy/dsl.py`, `planner/guardian.py`) and in CARF (Guardian + CSL-Core + OPA). Rego withdrawn (ADR-0006). |
| **6 — Evaluation** | **Built, self-verifying, and mutation-checked** | ONE gate reached three ways (SPEC-0012, DG-1..DG-24) with a four-value exit contract; 307 tests; a zero denominator reports NOT MEASURED; a guess that partly fits is never GREEN; steps run under the *governed* project's interpreter; nothing crashes on the tree under test; `--dry-run` inspects without executing; harness overhead is measured (7ms here) against a failing-test ceiling; **16/16 mutants killed** over the honesty rules (SPEC-0008) |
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
semantic graph is valuable at 1,436 tracked files and pure overhead at 176.

They therefore activate per *task class*, never per keystroke, and only on
measured friction: a refactor whose blast radius was mis-predicted, or a
retrieval that a lexical search could not satisfy. Until then the repository
map (RM-1..RM-8) is the whole semantic layer, and it costs 2,245 characters.

---

## Evolution steps

| Level | Trigger | State |
| :--- | :--- | :--- |
| **0 — Scratch** | — | Passed |
| **1 — Solo project** | Persistent lifecycle | **Current.** Constitution, specs, ADRs, deterministic gate, CI, bounded memory, working generative loop |
| **1.5 — Portable** | Governing a second repository | **Reached 2026-08-12.** All 12 criteria of ADR-0009 hold; `council` 11/11 and `climatenews` 2/2, both GREEN, each wrapping its own gate |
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

- **16 pull requests merged in one day**, every one through a protected
  branch with required checks, squash-only, and an Article III trail.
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
  **This document was itself an instance**: it claimed 8 articles, 9 specs,
  74 requirements and 138 tests while the gate reported 10, 13, 142 and 307,
  and the README pointed at it as the live status. Prose the gate cannot
  compute drifts, including prose about drift.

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
