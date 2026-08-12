# SeptaCore

**A repository-native development harness that turns a specification into
merged, verified code — and refuses to claim a result it did not measure.**

Governance lives in version-controlled files rather than in a vendor's
configuration, so any agent shell drives it: Pi, Claude Code, Cursor, OpenCode.
One gate decides done-or-not. Zero runtime dependencies; Python ≥ 3.10.

New here? **[`GLOSSARY.md`](GLOSSARY.md)** defines every coined word in plain
English — and names the ones that should be retired.

```powershell
pipx install --editable C:\path\to\SeptaCore

cd C:\path\to\any-project
septacore init --dry-run     # see exactly what it would write; nothing is touched
septacore init               # writes one file: .septacore.json
septacore check --dry-run    # see what would run, run none of it
septacore check              # the gate
```

| | |
| :--- | :--- |
| Maturity | **Plateau reached** — all 12 criteria of [ADR-0009](specs/adr/0009-the-plateau.md) hold |
| Size | 3,108 LOC source · 4,121 LOC tests · **307 tests** · 0 runtime dependencies |
| Specification | 13 specs · **142 EARS requirements, every one bound to a test** · 10 constitutional articles · 9 ADRs |
| Gate | 6 built-in steps or a project's own · **4-value exit contract** · identical locally and in CI |
| Assertion strength | **16 of 16 mutants killed** over the honesty rules; 17 rules have no mutant yet |
| Ledger | 124 beads — 74 closed, 50 open, **no p0 outstanding** |
| Delivery | 44 squash-merged PRs, protected `master`, all green |
| Proven on | `archetypeagents/council` (11 of 11 steps) and `climatenews` (2 of 2) — both GREEN, each wrapping its own gate |
| Benchmarks | **None yet.** No performance claim here is benchmark-backed — see [§10](#10-how-this-could-be-proven-wrong) |

---

### Contents

[1. The problem](#1-the-problem-this-is-built-against) ·
[2. Getting started](#2-getting-started) ·
[3. Pipeline](#3-the-pipeline) ·
[4. What is built](#4-what-is-built) ·
[5. Seven planes](#5-the-seven-planes) ·
[6. The plateau](#6-the-plateau-where-harness-development-stops) ·
[7. Maturity](#7-adapting-to-project-size) ·
[8. Use cases](#8-use-cases) ·
[9. Antifragility](#9-antifragility) ·
[10. Falsification](#10-how-this-could-be-proven-wrong) ·
[11. Limitations](#11-honest-limitations)

---

## 1. The problem this is built against

Coding agents are already good at producing code that passes its own tests.
METR found that roughly **half of test-passing SWE-bench Verified PRs** from
leading 2024–2025 agents would not have been merged into the real repository,
largely through weak or gamed coverage. The failure is not capability. It is
**work that looks finished and is not**, arriving with a green check on it.

This repository reproduced that on itself: a mutation probe scored **24.5%**
behind a gate reporting *90 tests green, 55/55 requirements verified*.

So SeptaCore does not try to make a model write better code. It attacks the gap
between *green* and *correct*, with three properties:

1. **One gate.** Every red/green claim — human, CI, or agent — comes from the
   same code path. Three implementations of "the gate" existed here once; only
   one was honest, and it was the one the entry point CI names did not use.
2. **A defect is a specification failure first.** The gate said the system was
   sound and it was not, so the fix alone leaves the gate exactly as wrong as
   it was. The response is a requirement, then a test, then the fix.
3. **An unmeasured thing is never green.** *Your code is wrong* and *I could
   not check* are different answers, and a gate with only pass/fail must lie
   about one of them.

## 2. Getting started

**Install once, globally. Never copy the harness into a project** — two copies
drift, and this repository exists to make that kind of drift visible.

```powershell
pipx install --editable C:\path\to\SeptaCore
```

**Adopt a project.** `init` reads a great deal, writes one file, and refuses
rather than guess:

```
$ septacore init --dry-run
[init] repository: C:\...\council
[init] languages present - Python:60
[init] step check: task check   (from Taskfile.yml)
[init] warning: 'task' is not on PATH here, so 'check' will report
       could-not-measure until it is installed
[init] --dry-run, would write .septacore.json:
{ "steps": [ { "name": "check", "argv": ["task", "check"],
               "requires": ["Taskfile.yml"] } ] }
```

Every command it emits is **transcribed from something your project already
owns** — a wrapper script, a Taskfile, a Makefile, `package.json` scripts, or
the canonical invocation of a tool you have configured. It never invents one,
because a plausible command is worse than no command: it will be run.

It writes **one file** and nothing else. It will not create or modify your
`AGENTS.md`, `README.md`, `specs/` or anything pre-existing. If a declaration
already exists with different content, it refuses and names `--force`.

**Run the gate.**

```
$ septacore check --dry-run
[check] repository: C:\...\climatenews
[check] interpreter: C:\...\climatenews\venv\Scripts\python.exe
[check] WOULD RUN verify (canonical gate): C:\Program Files\Git\usr\bin\bash.EXE scripts/verify.sh
[check]   in C:\...\climatenews
[check] WOULD RUN frontend typecheck: C:\Program Files\nodejs\npm.CMD run typecheck
[check] --dry-run: 2 step(s) inspected, none executed
```

That is the **resolved** command, not the declared one — `npm` and `npm.CMD`
are different answers to "what will run here". Then drop `--dry-run`.

| Command | What it does |
| :--- | :--- |
| `septacore init` | Adopt: write `.septacore.json`. `--dry-run`, `--force`, `--with-ledger`. |
| `septacore check` | The gate. `--dry-run` inspects without executing. |
| `septacore ready` | Dependency-aware work; a task with an unclosed dependency is not offered. |
| `septacore claim / close <id>` | Move work through the ledger. |
| `septacore create --type … --title … --provenance …` | Log discovered work; provenance is mandatory. |
| `septacore mutants` | Do the honesty rules kill their mutants? |
| `septacore map --write` | Regenerate the repository map. |

Every subcommand takes `--repo` and prints the governed root before acting.

## 3. The pipeline

```mermaid
flowchart LR
  I[intent] --> S[EARS spec<br/>specs/]
  S --> A[decision<br/>specs/adr/]
  A --> B[work item<br/>.beads/issues.jsonl]
  B --> P[plan<br/>+ declared unknowns]
  P --> R[RED<br/>failing test]
  R --> G[GREEN<br/>minimum code]
  G --> C{{septacore check}}
  C -->|red| R
  C -->|green| D[PR → squash → protected master]
  D -.defect found.-> S
```

That dotted line is **Article IX**: a defect that reached a green gate returns
as a requirement and a test — never as a patch alone.

## 4. What is built

| Subsystem | Module | Spec | Reqs |
| :--- | :--- | :--- | :--- |
| Work ledger | `beads.py` | [SPEC-0001](specs/0001-beads-ledger.md), [SPEC-0004](specs/0004-beads-cli.md) | 17 |
| Core memory | `memory.py` | [SPEC-0002](specs/0002-core-memory.md) | 7 |
| Inference seam | `strategies.py` | [SPEC-0003](specs/0003-pi-strategy.md), [SPEC-0005](specs/0005-model-configuration.md) | 21 |
| Repository map | `repomap.py` | [SPEC-0006](specs/0006-repository-map.md) | 10 |
| Traceability | `traceability.py` | [SPEC-0007](specs/0007-spec-test-traceability.md) | 9 |
| **Mutation gate** | `mutation.py` | [SPEC-0008](specs/0008-mutation-gate.md) | 8 |
| Agent kernel | `agents/base.py` | [SPEC-0009](specs/0009-nooa-kernel.md) | 11 |
| Gate contract, skills | `skills.py`, `scripts/check.py` | [SPEC-0010](specs/0010-verification-gate.md) | 7 |
| Portability | `repo.py`, `cli.py` | [SPEC-0011](specs/0011-portable-operation.md) | 14 |
| **The gate** | `gate.py` | [SPEC-0012](specs/0012-declared-gate.md) | 24 |
| **Adoption** | `adopt.py` | [SPEC-0013](specs/0013-adoption.md) | 14 |

### 4.1 The gate — a contract, not a script

One implementation, reached three ways (`septacore check`, `scripts/check.py`,
`python -m septacore.gate`). Steps come from `.septacore.json` at the governed
root, or six built-ins when a project has declared nothing.

**The exit contract**, adopted from a real project's `verify.sh` rather than
reinvented, because two values cannot express the difference between *this code
is wrong* and *I could not tell*:

| Exit | Meaning |
| :---: | :--- |
| `0` | every applicable blocking step passed |
| `1` | a blocking step failed |
| `2` | **could not measure** |
| `3` | an advisory or ratchet step regressed |

**The honesty rules.** Each was written against a measured failure, and each is
bound by a test *and* a mutant:

- **A step whose paths are absent is NOT APPLICABLE**, never RED. A linter
  pointed at a directory that does not exist should not report failure.
- **Built-ins that only partly fit are never GREEN.** Measured on a real
  project with eleven gates of its own: one built-in applied, five skipped, and
  the gate printed GREEN. Built-in steps are a *guess* about an unknown
  repository; a declaration is that repository's *claim*.
- **Python steps use the governed project's interpreter**, resolved from its
  own `.venv`/`venv` — never the one the harness happens to be installed in.
  Running a project's suite under the harness's dependency set verifies the
  harness while naming the project.
- **A wrapped gate keeps its own meaning.** A step may declare an `exit_map`,
  so wrapping a gate with a four-value contract does not flatten it to RED.
- **The gate never crashes on the repository it is verifying.** A PATHEXT shim,
  a moved `cwd`, an unimportable module, a step that hangs — all report *could
  not measure*, and the run continues.
- **The summary's arithmetic closes**: ran + not applicable + could not measure
  equals the steps attempted.
- **Installed-ness is proven, not guessed.** `AGENTS.md` is an industry-standard
  filename; only an artifact SeptaCore itself writes counts.
- **The harness reports its own overhead** separately from the work it runs —
  7 ms on this repository, 166 ms on an 11-step project.

### 4.2 The data plane — a Git-bound ledger

`.beads/issues.jsonl`: one JSON object per line. No database, no service, no
API key. It diffs, it merges, it inherits the repository's access control.

Readiness is *computed*, not asserted — a task with any unclosed dependency is
excluded, so the queue cannot hand out work that cannot start. Provenance is
mandatory: every item names what caused it. Invalid writes leave the file
untouched. `init --with-ledger` bootstraps one into a foreign project.

### 4.3 The semantic layer

`llms.txt` is a deterministic scan — every module with its docstring summary,
every spec and ADR by id and title, the exact gate and ledger commands. Capped
at 4,000 characters, tracked in Git, and **regenerated and compared by the
gate**, so it cannot drift from the tree it describes. A generated map allowed
to go stale is worse than none, because it misleads with authority; a map that
was never true is worse still, which is why it now refuses on a repository it
cannot honestly describe.

Alongside it the gate reports a **language census**, marking any language no
blocking step touches — so a narrowed gate is visible rather than inferred.

### 4.4 Memory architecture

| Tier | Role | Status |
| :--- | :--- | :--- |
| **L1 core memory** | `MEMORY.md` + `USER.md`, injected into every model call | **Built**, capped *and* floored |
| **L2 episodic** | decision history surviving a clone | Seam declared, **does not hold** — `history/` is gitignored |
| **L3/L4 semantic** | hybrid retrieval | Absent; no trigger fired |

The cap stops context rot; the floor is the more interesting half and came from
a measurement — the gate once printed `GREEN - manifests within caps` in a
directory with no manifests at all.

**The per-call budget**, recomputed at `a52890d`: 417 chars of agent identity +
4,891 of core memory + 2,950 of repository map = **8,258 fixed**, against 1,057
of actual task. At an 87% fixed share the lever is not compressing what is
injected — it is not injecting what is not needed. That work is gated behind
the run record, so the saving can be shown rather than assumed.

### 4.5 The execution kernel — typed agents

Agents are typed dataclasses. State lives on the instance; deterministic work
is a plain method; a method whose body is `...` is filled in by a model.

**The rule that matters: a method's docstring *is* its prompt.** The class
docstring is the system prompt, the method docstring is the instruction, the
return annotation is the output contract. Editing the code edits the prompt —
there is no second source to drift.

`LLMStrategy.complete(GenerativeCall)` is the **only** path from typed code to
a model, which is what makes routing, caching, policy and telemetry attachable
in exactly one place later. Generative methods produce values; only
deterministic methods apply effects, and the Pi adapter enforces that
physically with `--no-tools`.

Every generative output contract must carry a field in which the model declares
what it does not know. Prose asking a model to flag uncertainty is advice it may
skip; a required field on a frozen dataclass is something the decoder refuses to
build without.

### 4.6 Assertion strength — the mutation gate

`septacore mutants` applies a **declared catalog** of deliberate defects to the
honesty rules and asks, for each, whether that rule's own tests notice.

Its first run found three rules that read correct and were not bound — including
one where `always report zero overhead` satisfied *every* assertion written for
it. That was a defect caught by eye an hour earlier and fixed; the test written
for the fix did not bind it. All three are bound now: **16 of 16 killed.**

The run also names the **17 honesty requirements no mutant attacks yet**,
because a score over a catalog that omits half the rules is a zero denominator
wearing a percentage. And a mutant that is *equivalent* on the running platform
— PATHEXT shims on POSIX, case-insensitivity on a case-sensitive filesystem —
is reported NOT APPLICABLE rather than survived, because deleting the code a
false survivor lands on removes a guarantee that holds elsewhere.

## 5. The seven planes

```mermaid
flowchart TB
  subgraph active["Built and enforced"]
    P1[Plane 1 · Specification<br/>constitution · EARS · ADRs · ledger]
    P2[Plane 2 · Execution<br/>typed kernel · one seam · skills]
    P3[Plane 3 · Memory L1<br/>capped+floored · generated map]
    P6[Plane 6 · Evaluation<br/>ONE gate · 4 exit states · mutation]
  end
  subgraph absent["Not built"]
    P1f[Plane 1 · front half<br/>intake → wave compiler]
    P4[Plane 4 · Routing<br/>REJECTED on evidence]
    P5a[Plane 5 · Transport<br/>measured ~1% gain]
    P5b[Plane 5 · Trust/policy<br/>no call site asks]
    P7[Plane 7 · Refinement<br/>doubly blocked]
  end
  P1f -.next.-> P1
  P1 --> P2 --> P6
  P3 --> P2
  P6 -.Article IX.-> P1
  P5b -.needs a decision point.-> P2
```

| Plane | Status | What exists / what unblocks it |
| :--- | :--- | :--- |
| **1 Specification** (back half) | **Built** | 10 articles, 13 specs, 142 requirements, 9 ADRs, dependency-aware ledger, traceability enforced |
| **1 Specification** (front half) | Next | Intake and the intent→waves compiler (`septa-57`, `septa-60`) |
| **2 Execution** | Partial | Typed kernel, 1 agent class, 1 inference seam, 3 gated skills. No *implementing* agent; structured output validates shape but not scalars |
| **3 Memory L1** | **Built** | Capped *and* floored; map regenerated and compared |
| **3 Memory L2** | Seam broken | `history/` is gitignored, so nothing survives a clone (`septa-41`) |
| **4 Epistemic routing** | **Rejected on evidence** | Measured **61.2%** against a 44.9% baseline; Chaotic recall **0%**. Reopening needs new measurement, not a trigger |
| **5 Context transport** | Not justified | Compression measured **0.9–1.4%** compressible (n=93), plus a contract-corrupting incident |
| **5 Trust / policy** | **No seam** | No call site asks "is this permitted". Trigger: agent write credentials or an MCP integration |
| **6 Evaluation** | **Built, self-verifying** | One gate, 24 requirements, 4 exit states, census, dry-run, overhead budget, mutation catalog |
| **7 Supervised refinement** | Doubly blocked | Presupposes 3-L2 and 5-policy |

**Three of those rows are the most valuable output of this project.** Planes 4,
5-transport and the Rego/Rust language pre-commitments were *removed* on
measurement rather than deferred with an optimistic trigger.

## 6. The plateau — where harness development stops

The harness must not become a permanent project of its own. So the stopping
rule is a property, not a feature count:

> **The harness stops being the project when it can govern a repository that is
> not itself, without lying about it.**

[ADR-0009](specs/adr/0009-the-plateau.md) makes that twelve mechanically
checkable criteria. **All twelve hold**, and the capstone was run rather than
argued:

| | `archetypeagents/council` | `climatenews` |
| :--- | :--- | :--- |
| Steps | **11 of 11 ran** | **2 of 2 ran** |
| Verdict | GREEN, exit 0 | GREEN, exit 0 |
| Its own gate | 11 `uv run` steps from its Taskfile | `scripts/verify.sh` + `npm run typecheck`, wrapped |
| Interpreter | the project's own `.venv` | the project's own `venv` |
| Step time · harness overhead | 9.9 s · 166 ms | 149.8 s · 461 ms |

Neither project was made to fabricate an artifact. Each got one file and kept
its own gate.

**The rule that makes the plateau hold:** after it, a harness change requires
**provenance from a governed project**. A defect observed while governing real
work becomes a requirement and a test; a defect *imagined* while reading harness
source becomes a low-priority item and waits for something real to push back.
One exception, stated so it cannot be stretched: a p0 in the gate found by the
gate itself remains admissible.

**Explicitly deferred**, and not prerequisites for use: the run record and
instrumentation, the benchmark arms, the intake compiler, and everything
trigger-gated. Those are the first work to do *with* the harness — and the two
projects above are two of the four corpus strata the benchmark design asks for,
so adoption produces the instrument.

## 7. Adapting to project size

The harness is meant to give a **different, smaller, correct answer** for a
small project than a large one.

| Level | Trigger | What activates |
| :--- | :--- | :--- |
| **0 Scratch** | throwaway | constitution + formatter |
| **1 Solo** | persistent lifecycle | Planes 1, 2, 3-L1, 6 |
| **1.5 Portable** | governing a second repository | declared steps, `--repo`, `init` |
| **2 Growing** | measured context rot | L2 episodic ledger, selective injection |
| **3 Production** | shared ownership, agent write credentials | policy gateway, security regression scenarios |
| **4 Autonomous** | long-horizon parallel work | Plane 7 |

Promotion is evidence-gated **in both directions**: a level activates on
measured friction and is removed on measured absence of benefit. Four
capabilities have been cancelled this way.

**Adoption is subtractive.** A project must never be made to fabricate an
artifact to get a verdict — `init` writes one file at any project size, and the
specification, memory and skill stages become applicable only when a project
asks for them. Measured cost of that adaptivity: **7 ms** of harness overhead on
this repository, **166 ms** on an 11-step project, **461 ms** on a 1,300-file
one — against a 500 ms ceiling that is now a failing test rather than a promise.

## 8. Use cases

**Adopting an existing project.** The gate *wraps* the incumbent rather than
replacing it. Two projects in this portfolio have a **better** gate than
SeptaCore's built-ins — one with its own four-value exit contract — and
replacing either would be a regression. Declare them and contribute only what is
missing.

**Polyglot monorepos.** Per-step `cwd` and `requires` mean a backend, a frontend
and an infrastructure tree each get their own applicable steps, with the census
naming anything no blocking step covers.

**CI/CD, IaC and serverless targets.** `terraform validate`, `checkov`,
`sam validate` — none of them Python, several needing credentials. That needs no
new plane: it is the declared gate plus the *could not measure* exit state,
without which a `terraform validate` failing for missing credentials reads as a
failing gate.

**Multi-repo, one install.** `--repo` selects the target, the governed root and
interpreter are printed before anything runs, and resolution refuses to escape
into an enclosing repository.

**Multi-shell teams.** Pi, Claude Code, Cursor and OpenCode read one constitution
through thin pointers that deliberately restate nothing. Logic lives in
repository artifacts, so switching shells is not a re-architecture.

**Audit-heavy codebases.** Every change reconstructible from spec + ADR + work
item + test + provenance, in Git, inheriting existing access control — no
separate observability stack to harden.

**Harness research.** The single inference seam plus the run record make this a
usable instrument for measuring harness changes.

## 9. Antifragility

A failure makes the system permanently stronger, because the response is a new
requirement and a new test — not just a patch. Robustness returns you to where
you were; this is meant to leave you better off.

```mermaid
flowchart LR
  D[defect reaches a green gate] --> R[requirement<br/>+ provenance note]
  R --> T[test that would have caught it<br/>confirmed red, then green]
  T --> F[the fix]
  F --> G[the gate anchors it forever]
  G -.next defect.-> D
```

| Negative signal | The permanent property it produced |
| :--- | :--- |
| Mutation probe scored **24.5%** behind a green gate | assertion strength became a measured property |
| A live call hung **nine minutes with zero bytes** | detach stdin; then *every step is time-bounded* |
| Three stages printed GREEN over an empty tree | a zero denominator is NOT MEASURED |
| A stage that linted zero files printed RED | not applicable ≠ failed ≠ could not measure |
| GREEN from 1 of a project's 11 real gates | a guess that partly fits is not a verdict |
| The gate crashed on `npm` | run the path `which` resolved; never crash on the tree under test |
| Wrapping a 4-value gate flattened it to RED | a wrapped gate keeps its own meaning |
| `AGENTS.md` convinced the harness it was installed | installed-ness is proof, never a shared filename |
| A test passed locally and failed on CI | it had passed **by coincidence** — PATH resolved the same interpreter |
| "Always report zero overhead" survived every test | the mutation catalog found what the fix's own test could not |

Five **anti-scatter mechanisms**, each a gate stage rather than an intention:
core memory capped *and* floored; the map regenerated and compared; every
requirement claimed by a test's name; every skill parsed and its commands
resolved; and any stage that measures nothing fails.

**What is deliberately not built:** automated self-modification. Antifragility
here means failures become permanent tests, not that the harness rewrites
itself.

## 10. How this could be proven wrong

[ADR-0008](specs/adr/0008-benchmark-design.md) pre-registers the design,
including the prediction, so it can fail honestly.

- **The primary metric is merge-worthiness, not pass@1**: of tasks whose tests
  pass, how many survive injected mutants with no assertion weakened.
- **The baseline is the same model in the same shell with the harness off** —
  same task, deadline and seed.
- **Harness overhead is reported separately** from step execution, or the
  benchmark measures pytest and calls it SeptaCore.
- **Ten dimensions**, each with a denominator and a power gate — including
  long-horizon completion and constitutional adherence over N turns.

**Pre-registered prediction:** near-flat pass@1, materially better
merge-worthiness and traceability, worse wall-clock on trivial tasks, better on
long-horizon ones. If merge-worthy rate comes back flat, the central claim of
this harness is unsupported and will be said so publicly.

## 11. Honest limitations

**Unproven.** No benchmark result supports any performance claim. SeptaCore has
never been measured on SWE-bench, Terminal-Bench or any public suite, and the
hypothesis that TDD-plus-mutation rails beat a standard harness on long-horizon
tasks is untested. Two of the measurements above actively contradict claims made
elsewhere about routing gains and token savings.

**Young, and largely self-measured.** Days old. Most validation comes from
SeptaCore governing SeptaCore — and every high-severity defect it has found came
from pointing it at something else. That remains the standing failure mode this
project designs against: reasoning about the harness from inside the harness.

**Known gaps, all logged:**

- The harness's **environment** leaks into a governed project's steps —
  `VIRTUAL_ENV` is inherited. `uv` warned about it on all eleven council steps
  and ignored it correctly; a less careful tool would not (`septa-123`).
- The **census under-claims on a wrapper**: `bash scripts/verify.sh` does not
  spell `python`, so every language shows as uncovered although the script runs
  pytest, ruff and mypy. A declared `covers` field is the fix (`septa-98`).
- **A declared step naming a bare launcher is PATH-dependent** — on Windows
  `bash` can resolve to WSL, which sees a different filesystem (`septa-120`).
- The **repository map refuses** on any project without `src/septacore/` rather
  than mapping it; generalising is a feature, not a bug fix (`septa-122`).
- Work item ids **hardcode the `septa` prefix**, so a governed project's items
  are named after this repository (`septa-121`), and ids are allocated from the
  local ledger max, so concurrent branches collide (`septa-93`).
- The **L2 memory seam does not hold**: `history/` is gitignored, so a clone
  inherits no decision history (`septa-41`).
- Structured output validates **shape but not scalar types** (`septa-34`).
- Articles I, VI and VIII are enforced by discipline, not mechanism.
- Required approvals are **0** — GitHub forbids self-approval and this is a solo
  project, so a PR is compulsory and green but not independently reviewed.
- **17 honesty requirements have no mutant yet**, so their tests are unproven in
  the way the other 16 are proven.
- 50 items open, 18 of them priority 1. No p0 outstanding.

## Documentation

| | |
| :--- | :--- |
| [`GLOSSARY.md`](GLOSSARY.md) | **Start here if a word sends you looking.** Every coined term in plain English |
| [`AGENTS.md`](AGENTS.md) | The constitution — authoritative for every agent, in every shell |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Live plane status |
| [`llms.txt`](llms.txt) | Generated repository map, injected into every model call |
| [`specs/`](specs/) | EARS requirements · [`specs/adr/`](specs/adr/) decisions, including the cancellations |
| [ADR-0009](specs/adr/0009-the-plateau.md) | Where harness development stops, and the rule that keeps it stopped |
| [`.pi/skills/`](.pi/skills/) | Executable lifecycle instructions, gated for integrity |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to change this project — the test-first rule, the requirement trail, what is out of scope |
| [`SECURITY.md`](SECURITY.md) | The trust boundary: the gate executes commands a repository declares. Read before pointing it at code you did not write |
| [`docs/history/`](docs/history/) | The original blueprint and early research, kept unedited and superseded |

## License

[Apache-2.0](LICENSE). Contributions are welcome — read
[`CONTRIBUTING.md`](CONTRIBUTING.md) first, because the process is stricter
than most and enforced by a command rather than by review.

## The one rule that matters

No implementation code before a confirmed failing test. Read `AGENTS.md` before
anything else — human or agent.
