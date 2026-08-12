# SeptaCore

**A repository-native development harness that turns a specification into
merged, verified code — and refuses to claim a result it did not measure.**

Governance lives in version-controlled files rather than in a vendor's
configuration, so any agent shell drives it: Pi, Claude Code, Cursor, OpenCode.
The harness has one oracle, one inference seam, and one rule that cannot be
bypassed. Zero runtime dependencies; Python ≥ 3.10.

```powershell
pipx install --editable C:\path\to\SeptaCore

septacore ready                 # dependency-aware work, highest priority first
septacore claim septa-19        # take it
septacore check                 # lint · memory · map · traceability · skills · tests
septacore close septa-19
```

| | |
| :--- | :--- |
| Maturity | **Level 0/1** (Minimum Viable Harness) — [ADR-0001](specs/adr/0001-adopt-level-1-mvh.md) |
| Size | 2,039 LOC source · 2,463 LOC tests · **190 tests** · 0 runtime dependencies |
| Specification | 11 specs · **97 EARS requirements, every one bound to a test** · 10 constitutional articles · 8 ADRs |
| Gate | 6 stages, identical locally and in CI (3.10 + 3.13) · 4-value exit contract |
| Ledger | 90 beads — 46 closed, 2 in flight, 42 ready |
| Delivery | 26 squash-merged PRs, protected `master`, all green |
| Benchmarks | **None yet.** No performance claim in this document is benchmark-backed — see [§11](#11-how-this-could-be-proven-wrong) |

---

### Contents

[1. The problem](#1-the-problem-this-is-built-against) ·
[2. Daily loop](#2-the-daily-loop) ·
[3. Pipeline](#3-the-pipeline) ·
[4. What is built](#4-what-is-built-today) ·
[5. Seven planes](#5-the-seven-planes-built-rejected-and-remaining) ·
[6. Target architecture](#6-target-architecture) ·
[7. Maturity ladder](#7-maturity-ladder-mvh--production) ·
[8. Use cases](#8-use-cases) ·
[9. Antifragility](#9-antifragility-how-a-failure-becomes-a-permanent-property) ·
[10. Comparison](#10-how-this-differs-from-similar-harnesses) ·
[11. Falsification](#11-how-this-could-be-proven-wrong) ·
[12. Limitations](#12-honest-limitations)

---

## 1. The problem this is built against

Coding agents are already good at producing code that passes its own tests.
METR found that roughly **half of test-passing SWE-bench Verified PRs** from
leading 2024–2025 agents would not have been merged into the real repository,
largely through weak or gamed coverage. The failure is not capability. It is
**work that looks finished and is not**, arriving with a green check on it.

This repository reproduced that locally on itself: a mutation probe scored
**24.5%** behind a gate reporting *90 tests green, 55/55 requirements
verified*. Three-quarters of injected defects survived a suite that looked
authoritative.

So SeptaCore does not try to make a model write better code. It attacks the
gap between *green* and *correct*, with three properties:

1. **One oracle.** Every red/green claim — human, CI, or agent — comes from
   the same command. A gate that differs between local and CI is a defect in
   the gate, not a configuration detail.
2. **A defect is a specification failure first.** The gate said the system was
   sound and it was not, so the fix alone leaves the gate exactly as wrong as
   it was. The response is a requirement, then a test, then the fix
   ([Article IX](AGENTS.md)).
3. **An unmeasured thing is never green.** A stage with a zero denominator
   reports `NOT MEASURED` and fails. Absence may not masquerade as success.

Everything below is downstream of those three.

## 2. The daily loop

| Command | What it does |
| :--- | :--- |
| `septacore ready` | Dependency-aware ready work, priority 0 first. A bead with an unclosed dependency is not ready. |
| `septacore claim <id>` | `ready → in_progress`, so work in flight is visible in the ledger rather than inferred. |
| `septacore create --type bug --title ... --provenance ...` | Log discovered work. Provenance is mandatory — every bead names what caused it. |
| `septacore check` | The gate. Six stages, exit 0 = green. |
| `septacore close <id>` | Finish it. |
| `septacore map --write` | Regenerate `llms.txt` after adding or renaming a module or spec. |
| `python -m septacore.gate --repo <path>` | The **declared** gate (SPEC-0012) — steps from `.septacore.json`, for repositories that are not shaped like this one. |

Every subcommand accepts `--repo` and prints the governed root before it acts,
so a run against the wrong tree is visible in line one instead of inferred from
its results.

## 3. The pipeline

Governance is a property of this line. The line is the product.

```mermaid
flowchart LR
  I[intent] --> S[EARS spec<br/>specs/]
  S --> A[decision<br/>specs/adr/]
  A --> B[bead<br/>.beads/issues.jsonl]
  B --> P[TaskPlan<br/>+ declared unknowns]
  P --> R[RED<br/>failing test]
  R --> G[GREEN<br/>minimum code]
  G --> C{{septacore check<br/>6 stages}}
  C -->|red| R
  C -->|green| D[PR → squash → protected master]
  D -.defect found.-> S
```

That dotted line is **Article IX**. A defect that reached a green gate returns
to the pipeline as a requirement and a test — never as a patch alone.

## 4. What is built today

### 4.1 At a glance

| Subsystem | Module | Spec | Reqs | Enforced by |
| :--- | :--- | :--- | :--- | :--- |
| Work ledger | `beads.py` | [SPEC-0001](specs/0001-beads-ledger.md), [SPEC-0004](specs/0004-beads-cli.md) | 16 | tests + Article IV (no hand edits) |
| Core memory | `memory.py` | [SPEC-0002](specs/0002-core-memory.md) | 7 | gate stage 2 (cap **and** floor) |
| Inference seam | `strategies.py` | [SPEC-0003](specs/0003-pi-strategy.md), [SPEC-0005](specs/0005-model-configuration.md) | 21 | tests via an injected runner (no network, no spend) |
| Repository map | `repomap.py` | [SPEC-0006](specs/0006-repository-map.md) | 8 | gate stage 3 (regenerate-and-compare) |
| Traceability | `traceability.py` | [SPEC-0007](specs/0007-spec-test-traceability.md) | 7 | gate stage 4 (97/97) |
| Agent kernel | `agents/base.py` | [SPEC-0009](specs/0009-nooa-kernel.md) | 11 | tests + import-time failures |
| Gate + skills | `skills.py`, `scripts/check.py` | [SPEC-0010](specs/0010-verification-gate.md) | 6 | gate stage 5; the gate tests itself |
| Portability | `repo.py`, `cli.py` | [SPEC-0011](specs/0011-portable-operation.md) | 12 | tests over synthetic roots |
| Declared gate | `gate.py` | [SPEC-0012](specs/0012-declared-gate.md) | 9 | tests; wiring into `check` still pending |

SPEC-0008 is deliberately skipped: bead `septa-19` reserved that identifier for
the mutation gate before the specification existed, and renumbering would have
falsified a bead rather than a document.

### 4.2 The data plane — a Git-bound ledger

`.beads/issues.jsonl` is one JSON object per line: `id`, `type`, `priority`
(0 critical … 4 backlog), `status` (`ready` / `in_progress` / `blocked` /
`closed`), `title`, `deps`, `provenance`, `created`. No database, no service,
no API key. It diffs, it merges, it survives a clone, and it inherits the
repository's access control.

What the ledger guarantees, rather than what it stores:

- **Readiness is computed, not asserted.** A bead with any unclosed dependency
  is excluded from `ready` (BL-3), so the queue cannot hand out work that
  cannot start.
- **Provenance is mandatory.** Discovered work is appended with a tag linking
  the parent task (BL-4). Article IV forbids silently fixing something found
  in passing — it becomes a bead or it does not happen.
- **Invalid writes leave the file untouched.** An unknown bead id, an invalid
  status, or an unknown dependency raises and rolls back (BL-6, BL-7).
- **Work in flight is a state.** `claim` exists because a bead going from
  `ready` straight to `closed` hid the middle (PO-9) — a p0 defect once went
  from nonexistent to closed in a single commit.

The ledger is also the only thing an agent may plan from: `TriageAgent` sources
ready work exclusively through it (BL-8).

### 4.3 The semantic layer — deterministic, 2,717 characters

An agent that cannot see the repository invents plausible filenames. Measured
twice here: the harness proposed converting `beads.py` into a package unaware
that `memory.py` already solved the same problem, and proposed
`src/septacore/llm_strategy.py`, a file that does not exist.

The Level 1 answer is not a vector store. It is `llms.txt` — a deterministic
scan of the tree (RM-1), every module with the first line of its docstring
(RM-2), every spec and ADR by id and title (RM-3), and the exact gate and
ledger commands (RM-4). It is capped at 4,000 characters (RM-7), tracked in
Git (RM-5), and **regenerated and compared by the gate** (RM-6) — the same way
a formatter check works, so it cannot drift from the tree it describes.

A generated map allowed to go stale is worse than no map, because it misleads
with authority.

Alongside it, the declared gate reports a **language census** (DG-9): every
source language present in the governed root, with a marker on any language no
blocking step touched. It reports; it does not veto. A rule that failed the
gate whenever some language lacked coverage would be unenforceable on a
repository with vendored dependencies, and an unenforceable rule gets
disabled — taking the honest reporting with it.

**Where the heavier semantics belong.** Causal analysis, a semantic graph and
Bayesian uncertainty are worth having, and [ARCHITECTURE.md](ARCHITECTURE.md)
draws the boundary that keeps them affordable: they belong to the **decision
plane, not the edit plane**. "What breaks if this API changes" is valuable
before a large refactor and worthless before a one-line fix. They activate per
*task class*, on measured friction, never per keystroke. Until then the map is
the whole semantic layer and it costs 2,717 characters.

### 4.4 Memory architecture

Three tiers, of which one is built, one is declared-and-broken, and two have
not fired their trigger.

| Tier | Role | Status |
| :--- | :--- | :--- |
| **L1 — Core memory** | Un-evictable anchor: `MEMORY.md` (project facts, cap 4,000 chars) + `USER.md` (operator/environment, cap 2,000) | **Built and enforced** |
| **L2 — Warm episodic** | Decision history, run records, prior plans | **Seam declared, does not hold** — `history/` is gitignored, so nothing survives a clone (`septa-41`) |
| **L3/L4 — Cold semantic** | Hybrid dense + BM25 + graph retrieval | Absent; no trigger fired at this size |

L1 is capped **and floored**. The cap stops context rot; the floor (CM-7) is
the more interesting half and came from a measurement: running the gate in a
directory with no manifests printed `GREEN - manifests within caps` and exited
0. An absent anchor is indistinguishable from an empty one at the prompt, so a
missing manifest now fails the gate by name.

**The per-call budget, recomputed at `37f0c07`:**

| Component | chars | |
| :--- | ---: | :--- |
| Agent identity (class docstring) | 417 | the standing constraints |
| Core memory (`MEMORY.md` + `USER.md`) | 4,201 | injected every call (CM-6) |
| Repository map (`llms.txt`) | 2,717 | injected every call (RM-8) |
| **Fixed anchor per call** | **7,335** | **≈ 87%** |
| The actual task (method docstring) | 1,057 | ≈ 13% |

That ratio is the argument against compression and for relevance. Compression
was measured in this stack at a **0.9–1.4% compressible share** (n=93, mean
26,171-token context), plus a live incident where it corrupted the prompt it
was compressing. At an 87% fixed share the lever is not compressing what is
injected — it is **not injecting what is not needed**. A structural task needs
the map; a one-line fix does not. That work (`septa-66`) is deliberately gated
behind the run record, so the saving can be shown rather than assumed.

### 4.5 The specification system

Four artifact classes, each with a different job:

- **The constitution** — [`AGENTS.md`](AGENTS.md), 10 articles. The behavioral
  envelope. No skill, prompt, tool or shell configuration may override it.
  Article I is the TDD Iron Rail; Article II is the agent pattern; Article III
  is spec-first ordering; Article IX turns defects into requirements; Article X
  is the duty to dissent — *with evidence*, since an objection without evidence
  is friction rather than dissent.
- **Specifications** — `specs/*.md`, 97 EARS requirements. Each is one testable
  property in one of the EARS patterns (Ubiquitous / Event-driven /
  State-driven / Unwanted), with an identifier like `GT-6` or `PO-11`.
- **Decisions** — `specs/adr/*.md`, 8 ADRs. Why a capability was adopted,
  deferred, or **cancelled**, with the measurement attached.
- **Work** — `.beads/issues.jsonl`. Every change traces to a spec and a bead.

**The binding is mechanical.** Stage 4 extracts every declared EARS identifier
and treats it as covered only when it appears in the **name or docstring of a
test function** or its enclosing class (TR-2). Anywhere else — a module
docstring, a comment, fixture data — claims nothing (TR-6). That rule is
narrower than the obvious one for a measured reason: `MC-7` was once reported
verified with no test at all, because the identifier occurred inside the prose
range `MC-1 .. MC-7` in a module docstring. Matching also refuses to let `BC-10`
satisfy `BC-1` (TR-5), and an unparseable test file fails the gate by name
rather than silently contributing zero references (TR-7).

The residual weakness is stated in the spec rather than implied: **a docstring
is a claim.** A test that names a requirement id asserts it verifies it, and
discussing an id without testing it is a false claim. Making that airtight
means a marker or registry instead of prose — deferred until a false claim is
observed in practice rather than constructed in a test.

### 4.6 The execution kernel — NOOA

Agents are typed Python dataclasses (`src/septacore/agents/`), following the
NVIDIA Object-Oriented Agents pattern. This is the only sanctioned way to
define agent behaviour, and the kernel is 170 lines with no dependencies.

```python
@dataclass
class TriageAgent(SeptaAgent):
    """You are the SeptaCore triage worker. …"""     # ← the system prompt

    repo_root: Path = field(default_factory=Path.cwd)   # ← typed state
    max_open_tasks: int = 1

    def ready_issues(self) -> list[Bead]:               # ← deterministic tool
        return self.ledger.ready()

    @generative
    def plan_task(self, bead: Bead) -> TaskPlan:        # ← generative loop
        """Produce a TaskPlan for the given bead. …"""  # ← the task prompt
        ...                                             # ← body is always `...`
```

The load-bearing properties:

- **State lives on the instance.** No module globals, no hidden dictionaries,
  no state smuggled through prompt text. `snapshot_state()` returns every
  declared field except injected collaborators (KN-8), and the inference
  surface is enumerable without reading source (KN-9).
- **The docstring *is* the prompt.** The class docstring is the system prompt
  (KN-1); the method docstring is the instruction (KN-2); the return annotation
  is the output contract (KN-3). Editing the signature mutates the prompt.
  There is no second prompt source and no prompt file to drift.
- **Deterministic work is never delegated.** Anything computable without a
  model — file IO, parsing, running checks, querying beads — is a plain typed
  method.
- **Generative methods have no side effects.** A model's decision must pass
  through a typed return value before it can touch the filesystem. The Pi
  adapter enforces this physically with `--no-tools`.
- **It fails loudly and early.** A `@generative` method with a blank docstring
  raises `TypeError` at class-definition time (KN-5) — a blank docstring is a
  blank prompt, and it should fail at import, not at inference. A missing
  strategy raises **before any prompt is compiled** (KN-6), because compiling
  first once produced a core-memory overflow error that named the wrong fault.
- **Uncertainty is a field, not a request.** Every generative output contract
  must carry a field in which the model declares what it does not know
  (KN-10). Prose asking a model to flag uncertainty is advice it may skip; a
  required field on a frozen dataclass is something the decoder refuses to
  build without. `TaskPlan.open_questions` exists because the original contract
  obliged a plan, a failing-test path, steps and a rationale — and nothing about
  what the plan depended on being true. Every plan it produced was
  unconditionally confident by construction (KN-11).

**One inference seam.** `LLMStrategy.complete(GenerativeCall) -> Any` is the
only path from typed code to a model. That single seam is what makes routing,
compression, policy evaluation and telemetry attachable in exactly one place
later — and it is why a second inference client is explicitly *not* forked from
elsewhere (ADR-0006).

The shipped adapter targets the Pi terminal agent and encodes three empirical
findings as requirements rather than folklore: prompts travel as files because
a newline in any argv value makes Pi exit silently with a 150-byte stream
(PS-12); the JSONL event stream is the health signal because Pi exits 0 on hard
API failures (PS-6); and the child's stdin is detached because Pi blocks
forever on an open one (PS-14).

Provider and model are deployment configuration, not source code: default
`opencode-go` / `deepseek-v4-pro`, overridable by argument then environment
(MC-2), with a missing credential raising **before any subprocess starts**,
naming the exact variables (MC-4). The default model is evidence-based — in the
measured six-model screen at a 900 s deadline `deepseek-v4-pro` matched
`glm-5.2`'s accuracy (11/12) at half the shadow cost ($0.5956 vs $1.1668),
while the `glm-5.2` route stalled the full 300 s returning 0 tokens on 2 of 2
recorded runs.

### 4.7 Agentic skills design

A skill is executable instruction: `.pi/skills/<name>/SKILL.md`, YAML
frontmatter declaring `name` and `description`, then the procedure. Three ship
today, and they map to the three lifecycle moments where an agent is most
likely to improvise:

| Skill | Triggered by | What it prevents |
| :--- | :--- | :--- |
| `spec-first` | any design/architecture intent | code that traces to no spec and no bead |
| `tdd-loop` | any build/implement/fix intent | implementation before a confirmed red state |
| `verify` | any "is this ready" moment | a claim of done that the gate did not produce |

Skills are project-scoped and take precedence over user-level and built-in
skills, and **a skill never authorizes bypassing Article I**.

The design constraint worth copying is what happens when a skill is *wrong*.
Across twelve merges, module names and requirement ids never drifted — a gate
stage recomputes them. Every drift that was found lived in prose no stage
reads, and the worst of it was in the skills: two rows of the `verify` skill's
triage table pointed an agent at the *opposite* of the correct action after two
requirements landed, and a `beads create` command was missing two required
flags for weeks. An agent consults a triage table exactly when it is already
confused, and then does the wrong thing with full confidence.

So skill integrity became gate stage 5: every skill must parse, its `name` must
equal its directory name (GT-4), and every `python -m septacore.<module>` or
`python scripts/<file>` it cites must resolve (GT-5). The non-goal is stated
plainly in the spec: this checks that a skill is *well-formed*, not that it is
*correct*, and it resolves the target, not the invocation — so the missing-flags
defect that motivated it would still escape. That limit is recorded as a bead
(`septa-47`) rather than papered over.

**Shell pointers restate nothing.** `CLAUDE.md`, `.cursor/rules/septacore.mdc`
and `.pi/` all point at `AGENTS.md` and deliberately duplicate none of it. Two
copies drift, and this repository exists to make that kind of drift visible.

### 4.8 The gate — a contract, not a script

Six stages, in order, each printing its name and command before it runs (GT-1):

```
[check] repository: C:\Users\35845\SeptaCore
[check] lint (ruff): python -m ruff check src tests scripts
All checks passed!
[check] core memory caps: python -m septacore.memory
[core-memory] GREEN - manifests within caps
[check] repo map freshness: python -m septacore.repomap --check
[repo-map] GREEN - llms.txt matches the tree (2717 chars)
[check] spec traceability: python -m septacore.traceability
[traceability] GREEN - 97/97 requirements verified
[check] skill integrity: python -m septacore.skills
[skills] GREEN - 3 skills well-formed
[check] unit tests: python -m pytest
190 passed in 2.81s
[check] GREEN - all checks passed
```

*(Real output, with the absolute interpreter path shortened to `python` and
pytest's progress bar removed.)*

The stage list is pinned by a test SeptaCore owns (GT-3), so the gate cannot be
quietly narrowed; the first non-zero exit stops the run and propagates (GT-2).

**The honesty rules are the point.** A stage that measured nothing reports
`NOT MEASURED` and fails (GT-6). This was invisible from inside this repository
— `specs/` and `.pi/skills/` are never empty here — and was found only by
pointing the stages at a directory that is not SeptaCore:

```
[traceability] GREEN - 0/0 requirements verified   exit=0
[skills]       GREEN - 0 skills well-formed        exit=0
[core-memory]  GREEN - manifests within caps       exit=0   (two empty files)
```

Every one of those is the gate reporting success over an absence.

**The declared gate** ([SPEC-0012](specs/0012-declared-gate.md)) generalises
this so the harness can govern a repository that is not shaped like this one.
Steps come from `.septacore.json` at the governed root, or from the built-ins
when no declaration exists (DG-1). Each step is a `name` and an `argv` **list**
— never a shell string, so a step is identical on PowerShell and POSIX (DG-3) —
plus optional `cwd`, a `kind` of `blocking` / `advisory` / `ratchet`, and a
`requires` list of paths that make the step applicable.

```jsonc
{ "steps": [
  { "name": "lint",  "argv": ["python", "-m", "ruff", "check", "src"], "requires": ["src"] },
  { "name": "web",   "argv": ["npm", "test"], "cwd": "frontend", "requires": ["frontend/package.json"] }
]}
```

```
[check] repository: ...\demo
[check] lint
All checks passed!
[check] SKIP web - requires frontend/package.json
[check] 1 step(s) ran, 1 not applicable
[check] languages present - Python:1
[check] GREEN - all applicable steps passed            exit=0
```

Four exit states, adopted from the operator's own `verify.sh` rather than
reinvented, because two values cannot express the difference between *this code
is wrong* and *I could not tell*:

| Exit | Meaning | Rule |
| :---: | :--- | :--- |
| `0` | every applicable blocking step passed | |
| `1` | a blocking step failed | |
| `2` | **could not measure** | nothing was applicable (DG-5), or a step's executable is missing (DG-8) |
| `3` | an advisory or ratchet step regressed | |

The motivating defect: `ruff check src tests scripts` on a project whose code
lives in `backend/app` finds no paths, exits non-zero, and the gate reports
`RED`. A stage that linted **zero files** reported RED — the exact mirror of
GT-6. A missing toolchain is not a defect in the code under test, and a gate
that conflates them gets disabled in its first week.

*Current wiring, stated honestly:* `gate.py` ships with its nine requirements
bound to tests and runs today as `python -m septacore.gate`. `scripts/check.py`
and `septacore check` still execute the six built-in Python stages directly.
Routing both through the declared gate is remaining work.

### 4.9 Portability — knowing which repository you are governing

Every tool originally assumed it lived inside the repository it governed.
Installed with `pip`, the ledger resolved to `<venv>/Lib/.beads/issues.jsonl`;
worse, pointed at another project, the gate ran every stage with its own
checkout as the working directory and **reported GREEN about a repository it
never opened**. A portfolio audit across five real projects found it in all
five. It was unobservable from the inside, because governor and governed were
the same tree.

Root resolution is now a strict precedence (PO-1): explicit argument →
`SEPTACORE_REPO` → nearest ancestor carrying a governed marker (`AGENTS.md`,
`specs`, `.beads`, `scripts/check.py`) → the Git top level *only if it also
carries one* → the working directory. Never the location of the installed
module. Two of those clauses are scar tissue:

- **PO-6** — the first draft fell back to the Git top level unconditionally. On
  the operator's machine `C:\Users` is itself a Git working tree, so the
  harness would have taken the entire home directory as its subject and run a
  gate over it.
- **PO-11** — PO-6 alone was insufficient and the first implementation defeated
  it: a directory merely *named* `specs/` in an unrelated ancestor captured
  resolution before the guard was reached. The source carried a comment
  asserting this could not happen. That comment was false when written.

And **PO-12**, because a header and a verdict describing different repositories
is worse than either failing or refusing: `septacore memory --repo X` once
printed `X` and then validated SeptaCore's own manifests.

### 4.10 Delivery

Trunk-based, micro-PRs (~400 lines), squash-only, Conventional Commit subjects
whose body states the Article III trail and the Iron Rail evidence. `master` is
protected at the platform level, not by convention: direct pushes rejected,
both matrix legs of the `check` workflow required and up to date, linear
history, no force pushes, no branch deletion, and `enforce_admins` on so the
rules bind the repository owner too.

CI runs `python scripts/check.py` — the identical gate, no CI-only logic — on
Python 3.10 and 3.13, least-privilege token, in-flight runs superseded per ref.
GitHub secret scanning, push protection and Dependabot security updates are
enabled; all three were free and *disabled* until an audit found that Article V
was enforced by nothing, on the same day a live API key sat untracked-but-not-
ignored in the repository root while `git add -A` was in routine use.

## 5. The seven planes: built, rejected, and remaining

```mermaid
flowchart TB
  subgraph active["Built and enforced"]
    P1[Plane 1 · Specification<br/>constitution · EARS · ADRs · beads]
    P2[Plane 2 · Execution<br/>typed NOOA kernel · one seam · skills]
    P3[Plane 3 · Memory L1<br/>capped+floored manifests · generated map]
    P6[Plane 6 · Evaluation<br/>ONE gate · 6 stages · NOT MEASURED]
  end
  subgraph absent["Not built"]
    P1f[Plane 1 · front half<br/>intake → wave compiler]
    P4[Plane 4 · Routing<br/>REJECTED on evidence]
    P5a[Plane 5 · Transport<br/>measured ~1% gain]
    P5b[Plane 5 · Trust/policy<br/>no call site asks]
    P7[Plane 7 · Refinement<br/>doubly blocked]
  end
  P1f -.adopting.-> P1
  P1 --> P2 --> P6
  P3 --> P2
  P6 -.Article IX.-> P1
  P5b -.needs a decision point.-> P2
```

| Plane | Status | What exists | What is left, and what unblocks it |
| :--- | :--- | :--- | :--- |
| **1 Specification** (back half) | **Built** | 10 articles, 11 specs, 97 EARS requirements, 8 ADRs, dependency-aware ledger, traceability enforced | — |
| **1 Specification** (front half) | Adopting | — | Intake, elicitation and the intent→waves compiler; forked from `solutionfactory` under [ADR-0006](specs/adr/0006-single-repo-scope-and-extensions.md) (`septa-60`) |
| **2 Execution** | Partial | Typed kernel (11 reqs), 1 agent class, 1 generative method, 1 inference seam, 3 gated skills | No *implementing* agent yet; structured output validates shape but not scalars (`septa-34`) |
| **3 Memory L1** | **Built** | Manifests capped *and* floored; map regenerated and compared | — |
| **3 Memory L2** | Seam broken | `history/` named as the episodic seam | It is gitignored, so nothing survives a clone (`septa-41`). Blocks Plane 7. |
| **3 Memory L3/L4** | Absent | — | No trigger fired; unjustified at this size |
| **4 Epistemic routing** | **Rejected on evidence** | — | Measured **61.2%** vs a 44.9% three-tier baseline; Complex recall 11.8%, Chaotic **0%**; escalation fired 2/87, both false positives. Reopening requires new measurement that beats a simple baseline, not a trigger ([ADR-0005](specs/adr/0005-evidence-from-centralbrain.md)). |
| **5 Context transport** | Not justified | — | Compression measured **0.9–1.4%** compressible share (n=93) plus a contract-corrupting incident. Rust pre-commitment withdrawn. |
| **5 Trust / policy** | **No seam** | — | No call site anywhere asks "is this permitted". Exists in Python in `solutionfactory` (`policy/dsl.py`, `planner/guardian.py`) — unforked, not missing. Trigger: agent write credentials or an MCP integration (`septa-39`, `septa-65`). |
| **6 Evaluation** | **Built, self-verifying** | 6 stages; the gate tests itself; zero denominator = NOT MEASURED; declared steps with a 4-value exit contract | Mutation gate (`septa-19`) — trigger already fired, must run across the CI matrix (`septa-32`) |
| **7 Supervised refinement** | Absent, doubly blocked | — | Presupposes 3-L2 and 5-policy, neither of which exists |

**Three of those rows are the most valuable output of this project.** Planes 4,
5-transport and the Rego/Rust language pre-commitments were *removed* on
measurement rather than deferred with an optimistic trigger. Four capabilities
were cancelled this way and one was added, and both directions used the same
rule: the classifier's accuracy would have *been* the decision's accuracy, and
a 61.2% classifier is a 61.2% decision.

## 6. Target architecture

The spine stays **one repository** covering intake → blueprint → minimum viable
harness → daily development → production. Five repositories that must all be
present for a daily workflow is not a harness; it is an integration project,
and it fails the first time one of them is stale.

```mermaid
flowchart LR
  subgraph now["Built"]
    SPEC[EARS specs + ADRs]
    BEADS[dependency-aware ledger]
    KERNEL[typed NOOA kernel<br/>one inference seam]
    GATE[declared gate<br/>4 exit states]
    MEM[bounded core memory<br/>+ generated map]
  end
  subgraph next["Next, in dependency order"]
    INTAKE[intake → wave compiler]
    RUN[run record<br/>per-call telemetry]
    POLICY[policy evaluation point]
    EPISODIC[episodic ledger<br/>survives a clone]
    MUT[mutation gate<br/>across the CI matrix]
  end
  INTAKE --> SPEC --> BEADS --> KERNEL --> GATE
  MEM --> KERNEL
  KERNEL -. instruments .-> RUN
  RUN -. unblocks .-> SELECT[selective injection]
  RUN -. unblocks .-> TRIG[promotion triggers<br/>+ model-fit nudging]
  KERNEL -. one call site .-> POLICY
  GATE --> MUT
  EPISODIC -. required by .-> SRR[Plane 7]
  POLICY -. required by .-> SRR
```

**The dependency order is deliberate and it is not the exciting order.**

1. **The run record comes first.** Every promotion trigger in this repository is
   phrased as *measured friction*, and nothing measures. The schema is adopted
   verbatim from prior measured work rather than invented: per-axis validity
   `{outcome, latency, cost}`, harness-fault versus model-failure
   discrimination, tool call/error/repeat counts, and a reproducibility
   manifest (git commit, dirty flag, SHA-256 of harness and task, seed,
   deadline). It unblocks selective injection, promotion triggers, and
   cost/latency-based model-fit nudging — none of which may be built first.
2. **The policy seam comes before orchestration, not after.** Retrofitting
   fail-closed defaults onto a running fleet of autonomous workers is far
   riskier than establishing them at the single call site that already exists.
3. **Plane 1's front half closes the loop from intent.** The blueprint always
   described one plane — *"compile high-level intent into deterministic,
   dependency-aware implementation waves prior to any code generation"* — and
   only the back half was built. The ledger already carries `deps` and computes
   readiness; what is missing is the compiler from an EARS specification to
   those waves.

**Extensions attach through declared seams and are absent by default:**

| Extension | Role | Why it is not spine |
| :--- | :--- | :--- |
| `agentlab` | Benchmarking harness changes | 12 harness adapters and a large corpus; needed to *decide*, not to *run* |
| `observabilitystack` | Cross-harness telemetry and PM feed | A running service with Postgres; the harness must work with no service present |
| `centralbrain` | Isolated-run execution | One adapter, OpenCode-only; the spine must not acquire a shell dependency |

The boundary is a testable property, not an intention: **with zero extensions
installed, the gate must pass and the daily commands must work.** If that stops
being true, an extension has become a dependency wearing a plugin's name.

## 7. Maturity ladder: MVH → production

The harness is meant to give a **different, smaller, correct answer** for a
small project than for a large one — not to impose the same structure on both.

| Level | Trigger | What activates | Cost |
| :--- | :--- | :--- | :--- |
| **0 Scratch** | throwaway | constitution + formatter | seconds |
| **1 Solo** | persistent lifecycle | **Planes 1, 2, 3-L1, 6** — where this repo sits | one gate command |
| **1.5 Portable** | governing a second repository | relocatable tools, `--repo`, declared gate steps | a `.septacore.json` |
| **2 Growing** | measured context rot, cross-domain maintenance | 3-L2 episodic ledger; selective injection | a ledger that survives a clone |
| **3 Production** | shared ownership, untrusted contributors, agent write credentials | mutation gate, policy gateway, security regression scenarios | real CI minutes |
| **4 Autonomous** | long-horizon parallel workflows | Plane 7 supervised recursive refinement | human-on-the-loop review capacity |

**Promotion is evidence-gated in both directions.** A level activates on
measured friction recorded in a superseding ADR, and is *removed* on measured
absence of benefit. No background daemon watches repository size. And after
[ADR-0005](specs/adr/0005-evidence-from-centralbrain.md), promotion requires a
search of **prior work, not only of this repository** — four triggers were
settled by evidence that already existed one directory away, while this project
spent a day deferring capabilities behind triggers nothing could fire.

**Adaptation is mechanical, not aspirational.** The same three primitives make
a two-file repository and a 1,400-file monorepo both get a correct answer:

- `requires` → a step whose paths are absent is **NOT APPLICABLE**, does not
  run, and does not count toward a pass (DG-4).
- The census → every language present is named, with a marker on any the
  blocking steps never touched (DG-9), so a narrowed gate is visible rather
  than inferred from a green line.
- The exit contract → *could not measure* is distinct from *failed*, so a
  missing toolchain never reads as a defect (DG-8) and a gate where nothing was
  applicable is never green (DG-5).

Measured cost of that adaptivity: **332 ms** for the whole gate on a two-file
project, **0.2 ms** to load the steps, **5 ms** for the census over 28 files and
**152 ms** over 1,334. On SeptaCore itself the gate takes 8.1 s, of which pytest
is nearly all. The harness's own cost is milliseconds; what costs seconds is the
work it runs, which the project would run anyway. (The census was **461 ms** for
28 files before it pruned ignored directories during the walk instead of after
— a 92× regression that only measurement caught.)

## 8. Use cases

**Greenfield, from intent.** Intake → spec → ADR → beads → the Iron Rail from
commit one. Today the back half is complete and the front half is being
adopted, so the entry point is an EARS spec rather than a paragraph of intent.

**Rescuing a scattered project.** The gate *wraps* an incumbent verify command
rather than replacing it. Two projects in this portfolio have a **better** gate
than SeptaCore's built-ins — `npm run check` across a 2×2 OS/Node matrix with a
Postgres service, and a `verify.sh` with a four-value exit contract — and
replacing either would be a regression. Declare them as steps and contribute
only what is missing: traceability, bounded memory, the ledger, the honesty
rules.

**Polyglot monorepos.** Per-step `cwd` and `requires` mean a backend, a
frontend and an infrastructure tree each get their own applicable steps, with
the census naming anything no blocking step covers.

**CI/CD, IaC and serverless targets.** `terraform validate`, `tflint`,
`checkov`, `sam validate`, a plan diff — none of them Python, several needing
credentials and a network. That needs no new plane: it is exactly the declared
gate plus the *could not measure* exit state, without which a `terraform
validate` failing for missing credentials reads as a failing gate. It also
matters more here than anywhere that a governance artifact **binds** something:
one project in this portfolio keeps three workflow files at
`apps/game/.github/workflows/`, where GitHub Actions never looks — CI that reads
as governance and executes never.

**Multi-repo, one install.** `--repo` selects the target, the governed root is
printed before anything runs, and root resolution refuses to escape into an
enclosing repository.

**Multi-shell teams.** Pi, Claude Code, Cursor and OpenCode read one
constitution through thin pointers that deliberately restate nothing. Because
logic lives in repository artifacts rather than platform configuration,
switching shells is not a re-architecture.

**Long-lived, audit-heavy codebases.** Every change reconstructible from
`spec + ADR + bead + test + provenance`, in Git, inheriting the repository's
access control — no separate observability stack to harden.

**Harness research.** The single inference seam plus the run record make this a
usable instrument for measuring harness changes, which is what
[ADR-0008](specs/adr/0008-benchmark-design.md) is for.

## 9. Antifragility: how a failure becomes a permanent property

This is the best-evidenced property the project has, and it is deliberately a
**rule about what to write, not a system that runs**.

```mermaid
flowchart LR
  D[defect reaches a green gate] --> R[requirement in specs/<br/>+ provenance note]
  R --> T[test that would have caught it<br/>confirmed red, then green]
  T --> F[the fix]
  F --> G[gate now anchors it forever]
  G -.next defect.-> D
```

Patching without the first two steps is forbidden: it restores the behaviour
and leaves the blind spot. Where the fix is already in place, the *mutant* is
the red state — apply it, watch the test fail, restore.

| Negative signal | The permanent property it produced |
| :--- | :--- |
| Mutation probe scored **24.5%** behind a green gate | 8 confirmed gaps closed; assertion strength became a measured property |
| A live call hung **nine minutes with zero bytes** | **PS-14** — Pi blocks on an open stdin; every unattended call was broken. ~1 minute with stdin detached. |
| Three stages printed GREEN over an empty tree | **GT-6** — a zero denominator is NOT MEASURED |
| A stage that linted zero files printed RED | **DG-4/DG-5/DG-8** — not applicable ≠ failed ≠ could not measure |
| `C:\Users` turned out to be a Git working tree | **PO-6/PO-11** — resolution must not escape into an enclosing repository |
| A header and a verdict named different repositories | **PO-12** — every subcommand acts on the resolved root |
| A prose range `MC-1 .. MC-7` claimed coverage | **TR-2/TR-6** — only a test's name or docstring is a claim |
| A missing manifest reported "within caps" | **CM-7** — core memory has a floor, not only a cap |
| A blueprint figure contradicted the operator's own data | **ADR-0005** — four capabilities cancelled on evidence |

Five **anti-scatter mechanisms** exist because this project's stated failure
mode is dissolving into documentation nobody checks. Each is a gate stage
rather than an intention:

1. Core memory is capped **and** floored — it cannot grow unboundedly or vanish.
2. The repository map is regenerated and compared — it cannot drift.
3. Every requirement must be claimed by a test's name or docstring — a spec
   cannot be written and forgotten.
4. Every skill must parse and its commands must resolve — instructions cannot
   rot.
5. A stage that measures nothing fails — absence cannot masquerade as success.

**Two boundaries, stated rather than implied.** First, what is *deliberately
not* built: automated self-modification loops. Antifragility here means
failures become permanent tests, not that the harness rewrites itself. Second,
the honest gap: this is **agent-dependent, not mechanised**. Each entry above
became a requirement because someone noticed and wrote one. Article IX makes it
a rule; it does not make it automatic. And the gate anchors only what it can
compute — prose is still unanchored, which is where every drift found so far
was hiding.

## 10. How this differs from similar harnesses

The differences below are **structural, not performance claims**. No benchmark
result supports any assertion that SeptaCore produces better outcomes than any
other tool; §11 is how that would be established or refuted.

| Dimension | SeptaCore | Rules/context files (CLAUDE.md, Cursor rules) | Orchestration frameworks (LangGraph, CrewAI, Agent Framework) | Autonomous products (Devin-class) | SDK + durable execution (Agents SDK + Temporal) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Where governance lives | Version-controlled repo artifacts, shell-agnostic | Repo files, per-tool format | Application code | Vendor-internal | Application code |
| What "done" means | One gate command, 4 exit states, `NOT MEASURED` is not green | Human judgement | Whatever CI says | Benchmark pass rate | Whatever CI says |
| Requirement → test binding | Enforced mechanically (97/97) | None | None | None | None |
| Response to a defect | Requirement + test **before** the fix (Article IX) | Patch | Patch | Patch | Patch |
| Prompt provenance | Class/method docstrings are the only prompt source | Prompt strings and templates | Prompt strings | Undisclosed | Prompt strings |
| Uncertainty | A required field in the output contract (KN-10) | Prose request | Prose request | Undisclosed | Prose request |
| Capability removal | Cancelled on measurement (4 so far) | n/a | n/a | n/a | n/a |
| Adapts to project size | Declared steps + `requires` + census | Static | Static | Static | Static |
| Portability | Shell- and provider-agnostic; zero runtime deps | Tool-specific | Framework lock-in | Product lock-in | SDK + service |
| Production maturity | **Two days old, unbenchmarked** | Widely used | Medium, research-favoured | Commercial | Used in production |

**What is genuinely different, in one line each:**

- **The gate is a contract with four exit states**, and *could not measure* is
  one of them. Most harnesses have two, which is why a missing linter reads as
  clean and a zero-test run reads as passing.
- **Every requirement is bound to a test by a gate stage.** Writing a
  specification nobody verifies is impossible to merge here.
- **A defect cannot be fixed without first becoming a requirement.** That is
  the difference between robustness (returning to baseline) and antifragility
  (a permanent new property).
- **The prompt has exactly one source.** Editing a class docstring edits the
  system prompt; there is no prompt file to drift from the code.
- **Capabilities get cancelled on evidence.** Four so far, including one the
  blueprint this project is built from insisted on.
- **The harness knows which repository it is governing**, and says so on line
  one — a property three of the five audited projects proved is not automatic.

**Where an alternative is genuinely better today:** anything needing durable
multi-step execution with retries and resumability (Temporal-backed SDKs),
managed cloud iteration at scale (Devin-class products), or mature graph
orchestration of many cooperating agents (LangGraph). SeptaCore has one agent
class and no orchestrator, by design and by evidence — the industry's own
guidance is to find the simplest solution and increase complexity only when
needed, which is the same doctrine as evidence-gated promotion.

**Anticipated potential, stated as a hypothesis rather than a result.** If the
mechanisms above hold at scale, the payoff is a harness whose *governance cost
stays flat while the project grows*: a 0.2 ms step loader and a 152 ms census
at 1,334 files, with the expensive parts (mutation, policy, episodic recall,
causal analysis) activating per task class and only on measured friction. The
end state is a single-repository path from intent to production where every
merged change is reconstructible from its spec, decision, bead, test and
provenance — and where the harness has removed as many capabilities as it has
added. That is the bet. It is not yet a measurement.

## 11. How this could be proven wrong

[ADR-0008](specs/adr/0008-benchmark-design.md) pre-registers the design,
including the prediction, so it cannot be rationalised afterwards.

- **The primary metric is merge-worthiness, not pass@1.** For each solved task:
  the produced tests pass, **and** injected mutants of the changed code are
  killed by those tests, **and** no assertion was weakened relative to the
  pre-task suite. Reporting pass@1 alone would hide the exact thing this
  harness targets.
- **The baseline is the same model in the same shell with the harness off** —
  same task, deadline and seed. Comparisons against other products confound the
  harness with the model, the scaffold and the budget.
- **Harness overhead is reported separately from step execution**, or the
  benchmark measures pytest and calls it SeptaCore. Pre-registered thresholds:
  gate overhead under 500 ms at any repository size; tokens per task reported
  absolutely and as a ratio; time to first measurement.
- **Ten dimensions**, each with a denominator and a power gate: merge-worthiness,
  quality, speed, long-horizon completion, context drift over N turns,
  reliability across seeds, transparency, traceability, self-healing
  (Article IX actually producing a permanent test), and adaptation across
  project sizes.
- **The deadline is a result, not a setting** — a prior corpus went 6/10 at
  180 s to 8/10 at 900 s, with four of five remaining failures being budget
  rather than comprehension.

**Pre-registered prediction:** near-flat pass@1, materially better
merge-worthiness and traceability, measurably worse wall-clock on trivial
tasks, and better wall-clock on long-horizon ones. If merge-worthy rate comes
back flat, the central claim of this harness is unsupported and will be said so
publicly.

## 12. Honest limitations

Read this before forming expectations.

**Unproven.** No benchmark result supports any performance claim. SeptaCore has
never been measured on SWE-bench, Terminal-Bench, or any public suite, and the
hypothesis that TDD-plus-mutation rails beat a standard harness on long-horizon
tasks is untested here. Claims elsewhere that this architecture yields large
token savings or routing gains are contradicted by two of the measurements
above.

**Young.** The repository is days old. Every number in it is reproducible, and
none of it has been maintained over time by anyone other than its author.

**Portable in design, not yet in wiring.** The declared gate exists and is
tested, but `scripts/check.py` and `septacore check` still run the six built-in
Python-shaped stages. Until they route through `gate.py`, adopting an incumbent
gate means invoking `python -m septacore.gate` directly.

**No `septacore init`.** Adopting the harness into an existing project is
currently manual.

**Known inconsistencies and gaps.**

- 29 mutation survivors reported but never individually verified (`septa-23`).
- Articles I, VI and VIII are enforced by discipline, not mechanism. Article V
  gained push protection; the rest have not.
- Required approvals are **0** — GitHub forbids self-approval and this is a
  solo project, so a PR is compulsory and green but not independently reviewed.
  This rises to 1 the moment a second contributor exists; until then, do not
  describe review as enforced.
- The Level 2 memory seam is declared and does not hold: `history/` is
  gitignored, so a clone inherits no decision history (`septa-41`).
- Structured output validates shape but not scalar types, so a mistyped plan
  decodes cleanly (`septa-34`).
- The repository map generates confidently false content for a repository
  without `src/septacore/`, and exits 0 (`septa-79`).
- Governed-marker matching is case-insensitive on NTFS, so a lowercase
  `agents.md` can capture resolution (`septa-80`).
- The skill gate validates command *targets*, not *arguments* (`septa-47`).
- Extensions (`agentlab`, observability, isolated-run execution) are named and
  triggered but not yet pluggable.
- 44 beads are open (42 ready, 2 in flight), 18 of them priority 0 or 1.
  [`ARCHITECTURE.md`](ARCHITECTURE.md)
  carries counts from an earlier landing and is being reconciled; where it and
  this file disagree on a number, the gate output is authoritative.

**Measured against a repository that is also its own subject.** Most validation
so far comes from SeptaCore governing SeptaCore. Dogfooding against unrelated
projects has already found defects invisible from the inside — including a gate
that verified *itself* and reported green about a tree it never opened. That
remains the standing failure mode this project designs against: reasoning about
the harness from inside the harness.

## Documentation

| | |
| :--- | :--- |
| [`GLOSSARY.md`](GLOSSARY.md) | **Start here if a word sends you looking.** Every coined term in plain English, and the ones that should be retired |
| [`AGENTS.md`](AGENTS.md) | The constitution — authoritative for every agent, in every shell |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Live plane status; supersedes the blueprint where they disagree |
| [`llms.txt`](llms.txt) | Generated repository map, injected into every model call |
| [`specs/`](specs/) | EARS requirements · [`specs/adr/`](specs/adr/) decisions, including the cancellations |
| [`.pi/skills/`](.pi/skills/) | Executable lifecycle instructions, gated for integrity |
| [Blueprint](Agentic%20Development%20Harness%20Blueprint.md) | Original aspiration, kept unedited with its contradictions annotated |

## The one rule that matters

No implementation code before a confirmed failing test. Read `AGENTS.md` before
anything else — human or agent.
