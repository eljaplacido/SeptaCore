# SPEC-0012: The Declared Gate

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-49, septa-67, septa-78, septa-91, septa-100, septa-105, septa-101, septa-102, septa-104, septa-107, septa-111, septa-112, septa-113, septa-114, septa-115, septa-127
- **Traces to:** SPEC-0010 (the gate's own contract, GT-1..GT-6),
  SPEC-0011 (portable operation), ADR-0006 (single-repo spine),
  AGENTS.md Article I (the gate is the only oracle)

## Motivation

The gate runs six Python-shaped stages hardcoded in source. Dogfooding
against five of the operator's real projects showed what that costs.

**It punishes a project for not being SeptaCore.** The lint stage runs
`ruff check src tests scripts`. On a project whose code lives in
`backend/app` and `frontend/src`, ruff finds none of those paths and exits
non-zero, so the gate reports:

```
[check] RED - lint (ruff) failed (exit 1)
```

A stage that linted **zero files** reported RED. That is the exact mirror of
the failure GT-6 forbids: GT-6 says a zero denominator must be NOT MEASURED
rather than GREEN, and here a zero denominator became RED. Both are the gate
reporting a verdict it did not earn.

**It cannot wrap what is already there.** Two projects in the portfolio have
a *better* gate than this one — `npm run check` across a 2×2 OS/Node matrix
with a Postgres service, and `scripts/verify.sh` with a four-value exit
contract. Replacing either would be a regression. The harness must be able to
declare an incumbent as a step and contribute only what is missing.

**It forces a small project to pretend.** A two-commit repository must
fabricate `specs/`, `.pi/skills/` and two memory manifests before it can get
lint and tests. That is the opposite of a *minimum viable* harness.

## Decision: JSON, not TOML

The declaration is `.septacore.json`. TOML would be the conventional choice
and cannot be used: `tomllib` arrived in Python 3.11, `requires-python` is
`>=3.10`, and a TOML dependency would break ADR-0001's zero-runtime-dependency
stance. This is not hypothetical — a test using `tomllib` passed locally on
3.13 and failed CI on 3.10 the same day this specification was written. JSON
is stdlib on every supported version and matches the ledger's existing JSONL
convention.

## Requirements (EARS)

### The declaration

- **DG-1 (Ubiquitous):** The gate shall read its ordered steps from
  `.septacore.json` at the governed root when that file exists, and shall
  otherwise use its built-in stages, so a repository that has declared
  nothing still gets a working gate.
- **DG-2 (Ubiquitous):** Each step shall declare a `name` and an `argv` list.
  It may declare `cwd` relative to the governed root, a `kind` of
  `blocking`, `advisory` or `ratchet`, and a `requires` list of paths that
  make the step applicable.
- **DG-3 (Ubiquitous):** `argv` shall be a list, never a shell string, so a
  step is identical on PowerShell and POSIX and cannot be reinterpreted by a
  shell.

### Applicability, and the honesty rules

- **DG-4 (State-driven):** While any path in a step's `requires` is absent
  from the governed root, that step shall be reported as NOT APPLICABLE,
  shall not run, and shall not count towards a pass.
- **DG-5 (Unwanted):** If every declared step is not applicable, then the
  gate shall report NOT MEASURED and fail. This is GT-6 at the gate level: a
  gate that ran nothing has verified nothing.
- **DG-6 (Ubiquitous):** The gate shall print a summary naming how many steps
  ran, how many were skipped, and why, so a narrowed gate is visible rather
  than inferred from a green line.

### The exit contract

- **DG-7 (Ubiquitous):** The gate shall exit `0` when every applicable
  blocking step passed, `1` when a blocking step failed, `2` when the gate
  could not measure, and `3` when an advisory or ratchet step regressed.

  Two exit values cannot express the difference between *this code is wrong*
  and *I could not tell*. The operator's own `scripts/verify.sh` already
  encodes this, written against measured failures: *"ruff must exist. A
  missing linter is 'could not measure', never 'clean'"*, and *"pytest exit 5
  = NO TESTS COLLECTED. The gate ran and verified nothing."* This requirement
  adopts that contract rather than reinventing a worse one.

- **DG-8 (Unwanted):** If a step's executable cannot be found, then the gate
  shall report *could not measure* for that step rather than a failure,
  because a missing toolchain is not a defect in the code under test.

### A wrapped gate keeps its own meaning

- **DG-17 (Ubiquitous):** A step may declare an `exit_map` from exit code to
  outcome — `passed`, `failed`, `could-not-measure` or `regressed` — so a gate
  that already has an exit contract keeps it when it is wrapped.

  Measured, and the irony is the point. `climatenews/scripts/verify.sh` exits
  `0/1/2/3` for pass / blocking failure / could not measure / advisory ratchet
  grew. **That is the contract DG-7 was adopted from**, quoted in this
  specification's own motivation. Wrapping it renders:

  ```
  child exits 2 ("could not measure")     -> [check] RED - verify (exit 2)   gate exit=1
  child exits 3 ("advisory ratchet grew") -> [check] RED - verify (exit 3)   gate exit=1
  ```

  The harness borrowed a four-value contract and then flattened it in the one
  operation — wrapping an incumbent — that the declared gate exists to perform.
  A gate that mislabels *could not measure* as RED trains its operator to stop
  reading the word, which is how DG-7 fails in practice rather than in theory.

- **DG-18 (Unwanted):** If a step declares no `exit_map`, or the child returns
  a code the map does not name, then zero shall mean passed and every other
  code shall mean failed. The gate shall not infer a meaning it was not told:
  most tools have no contract beyond zero-or-not, and guessing that `2` means
  *could not measure* everywhere would invent the same false precision this
  requirement exists to remove.

### The gate measures its own cost

- **DG-23 (Ubiquitous):** The gate shall record how long each step took and
  report its **own** overhead separately — wall clock minus the sum of the step
  durations — so the harness's cost is distinguishable from the cost of the
  work it runs.

  ADR-0008 pre-registers the threshold at **500 ms on a repository of any
  size**, and ADR-0009 P-6 makes it a plateau criterion. Both were unbackable
  as written: `StepResult` carried no duration, so the quantity had no
  representation anywhere in the code, and the only timing assertion in the
  suite covered the census in isolation.

  A number nobody computes is a claim, not a measurement. This requirement is
  what turns the ceiling into something a test can fail.

  The census is the one part of overhead that legitimately grows with the
  repository, and the budget is set to accommodate it: the rule is that
  overhead must not grow *faster* than the census does.

### The gate can be asked what it would do

- **DG-24 (State-driven):** While `--dry-run` is in effect, the gate shall
  print each applicable step's resolved argv, working directory and
  interpreter, and shall execute nothing.

  First contact with a repository currently runs its real test suite, with no
  opt-in and no way to look first. That suite may reach a database, spend
  credentials, or take twenty minutes; and even when it is harmless, pytest
  writes `.pytest_cache/` into a tree the harness claimed only to verify.

  The resolved argv is the point rather than the declared one: `npm` and
  `npm.CMD` are different answers to "what will run here" (DG-16), and the
  interpreter line is what makes DG-10 checkable before rather than after.

### Reading the declaration is itself fallible

- **DG-25 (Unwanted):** If `.septacore.json` cannot be read as a JSON object —
  because it is not decodable text, or its top level is an array, a string, a
  number or null — then the gate shall report *could not measure* naming the
  file, never raise and never report RED.

  DG-21 validates the *steps*; nothing validated the document around them, so
  two shapes an operator plausibly produces escaped as tracebacks:

  - **A bare array of steps.** `payload.get("steps")` on a list raises
    `AttributeError`, and the exit code was 1 — *a blocking step failed* —
    when the truth is that the gate could not read its own configuration.
  - **A file PowerShell wrote.** `Out-File` and `>` default to UTF-16LE on
    Windows, so `'{...}' | Out-File .septacore.json` produces a file the gate
    cannot decode. Through `scripts/check.py` that was a `UnicodeDecodeError`
    traceback; through the CLI it was swallowed into a bare RED.

  The rule DG-15 states for steps applies to the declaration too: the gate must
  not crash on the repository it is verifying, and *I could not read your
  configuration* is a different answer from *your code is wrong*.

### A declaration is validated, not interpreted

- **DG-21 (Unwanted):** If any field of a declared step has the wrong type, or
  the step carries a key the gate does not implement, then the gate shall raise
  a declaration error naming the step and the field. Keys beginning with `_`
  are comments and shall be ignored.

  Three measured failures, all from declarations a reasonable operator writes:

  - `"requires": "tests"` — a string rather than a list — became
    `('t','e','s','t','s')`, five required paths that never exist, so the step
    was permanently NOT APPLICABLE while looking declared. Silent, and it
    subtracts a step from the gate.
  - A step that is not an object, an `argv` of `null`, and a nested list inside
    `argv` each produced an unhandled traceback rather than a diagnostic.
  - `"env": {...}` — the first key an adopter reaches for — was accepted and
    silently discarded, so the step ran with the wrong environment and the gate
    called the result authoritative.

  The through-line: **a declaration the gate half-understands is worse than one
  it rejects.** A rejected declaration is fixed in a minute; a half-understood
  one produces a verdict.

  The `_` exemption exists because the declarations already in the field carry
  `_comment` keys explaining themselves to the next reader, and JSON has no
  comment syntax. Refusing them would punish documentation.

- **DG-22 (Ubiquitous):** A blocking failure shall outrank *could not measure*
  in the exit contract. If one step failed and another could not be measured,
  the gate shall exit `1`.

  The precedence was the other way round, so a single missing tool masked a
  genuine RED and reported it as "nothing was checked". Of the two facts, *your
  code is wrong* is both more certain and more actionable than *something else
  could not be checked* — and reporting the weaker one hides the stronger.

### No step runs unbounded

- **DG-20 (Unwanted):** If a step exceeds its wall-clock budget, then the gate
  shall terminate it and report *could not measure* naming the budget, rather
  than wait. A step may declare `timeout` in seconds; absent one, a finite
  default applies.

  `subprocess.run` was called with no `timeout=` at any layer, so a suite that
  hangs hangs the gate, forever, with no verdict. PS-14 is the precedent and it
  is not hypothetical: a live call sat for **nine minutes with zero bytes** on
  both streams before it was killed by hand. PS-14 fixed the cause it knew
  about — Pi blocking on an open stdin — and left the general case, which is
  that the gate has no way to stop waiting.

  *Could not measure* rather than *failed*, because the two are genuinely
  different and the gate cannot tell them apart: a killed step might have been
  a hang or might have been a legitimate twenty-minute suite. Reporting the
  budget by name is what lets the operator decide which, and raise it if the
  answer is the second.

  The default is deliberately generous rather than tight. A budget that kills
  honest work gets removed, and takes the protection with it.

### The summary must account for every step

- **DG-19 (Ubiquitous):** The summary shall account for every step attempted —
  ran, not applicable, and could not measure — so the three numbers add up to
  the number of steps the gate was given.

  Measured: a run of two steps, both unmeasurable, printed
  `[check] 0 step(s) ran, 0 not applicable`. Two steps vanished between the
  declaration and the summary. DG-6 exists so a narrowed gate is visible rather
  than inferred; a summary whose arithmetic does not close is narrowing that
  hides itself, and DG-15 made the could-not-measure bucket much easier to
  land in.

### The gate may not crash on the repository it is verifying

- **DG-15 (Unwanted):** If a step cannot be launched at all, then the gate shall
  report *could not measure* for that step and continue, never raise. A launch
  failure is DG-8's missing toolchain in a different disguise, and an
  unhandled traceback is the one verdict that helps nobody.

  Three launch failures are known and each was reachable from a declaration a
  reasonable operator would write:

  - **A shim executable.** `shutil.which("npm")` resolves `npm.CMD` through
    `PATHEXT`, so DG-8's guard passes; `subprocess.run(["npm", …])` with
    `shell=False` then raises `FileNotFoundError`. Measured on this machine.
    This is PS-11 one layer up — Pi was installed as `pi.cmd` and taught the
    same lesson about *resolution*; the gate learned it for the guard and not
    for the launch. The step must therefore be executed by the **resolved**
    path, never by the bare name.
  - **A `cwd` that does not exist.** A declaration naming `src/frontend` in a
    repository that has moved it raises rather than reporting.
  - **Anything else the OS refuses** — permissions, a directory named as an
    executable, an interrupted shim.

- **DG-16 (Ubiquitous):** A step shall be executed by the path `shutil.which`
  resolved, so the thing the gate checked for is the thing the gate ran.

### A guess that partly fits is not a verdict

- **DG-14 (Unwanted):** If the gate is running its **built-in** steps — the
  governed root declares nothing — and any built-in step was not applicable,
  then the gate shall not report GREEN. It shall report NOT MEASURED, say how
  many built-ins did not apply, and name the remedy.

  Measured on `archetypeagents/council`, a real project with eleven gates of
  its own (lint, format, typecheck, import contracts, an open-source boundary
  guard, schema drift, asset validation, docs, ADR audit, blueprint, tests):

  ```
  [check] SKIP lint (ruff)      - requires src, scripts
  [check] SKIP core memory caps - requires MEMORY.md
  [check] SKIP repo map freshness, spec traceability, skill integrity
  [check] 1 step(s) ran, 5 not applicable
  [check] GREEN - all applicable steps passed          exit=0
  ```

  One of eleven, and the word GREEN. Every line above it is true and the
  conclusion is false, which is the most dangerous shape a gate report can
  take — GT-6 with the denominator hidden one level up.

  The distinction that resolves it: **built-in steps are a guess about an
  unknown repository; a declaration is that repository's claim.** A guess that
  fits partly cannot support a verdict about the whole project, because the
  gate has no way to know what it did not look at. A declaration can, because
  the project wrote down what matters — so a declared step that skips is a
  design decision (an optional frontend, a platform-specific step) rather than
  a blind spot.

  This does **not** re-open the fabrication pressure ADR-0009 forbids. The
  remedy is to *declare*, never to invent `specs/`, `.pi/skills/` or memory
  manifests a project does not want.

### The interpreter, and what a step is actually run with

- **DG-10 (Unwanted):** If a built-in step invokes a Python interpreter, then it
  shall be an interpreter resolved from the **governed root** — `.venv` then
  `venv` — and never `sys.executable`, which is the interpreter the *harness*
  happens to be installed in.

  Measured against two of the operator's real projects. `builtin_steps()` bound
  `py = sys.executable`, so `septacore check --repo <climatenews>` would have run
  `…/SeptaCore/.venv/Scripts/python.exe -m pytest` inside a project that carries
  its own `venv/Scripts/python.exe` and its own dependency set. The suite would
  fail on imports and the gate would report RED about the harness's environment
  while naming the project's repository. `archetypeagents/council` is the same
  case through a different tool — every one of its Taskfile steps is `uv run`.

  This is PO-4 one level down. PO-4 fixed the working directory; the interpreter
  is the other half of "which repository is this verdict about", and it was still
  the harness's.

- **DG-11 (Unwanted):** If no interpreter can be resolved from the governed root,
  then Python steps shall report *could not measure* naming both remedies —
  create the environment, or declare steps in `.septacore.json` — rather than
  fall back to the harness's interpreter.

  Falling back is what produced DG-10's defect. A guess that is usually right is
  worse than an abstention here, because the failure is silent and the verdict
  looks ordinary.

- **DG-12 (Unwanted):** If a step invokes a Python module that the resolved
  interpreter cannot import, then the gate shall report *could not measure* for
  that step rather than a failure. `python -m ruff` with no ruff installed exits
  non-zero and is indistinguishable from a lint failure by exit code alone; it is
  DG-8's missing toolchain wearing a different hat.

  Classification happens **after** a non-zero exit, not before, so a green run
  pays nothing for it.

- **DG-13 (Ubiquitous):** The gate shall print the interpreter it resolved
  alongside the governed root, for the reason PO-4 prints the root: a run against
  the wrong environment must be visible in the header rather than inferred from
  the results.

### Against quiet narrowing

- **DG-9 (Ubiquitous):** The gate shall report the census of source
  languages present in the governed root alongside the steps that ran, so a
  language with no blocking step touching it is visible in the output.

  This is the risk the declaration creates and it must not be left implicit.
  GT-3 pins the built-in stage list in a test *SeptaCore owns*; moving the
  list into a file the governed repository controls reopens that hole one
  level down. A repository could pass by declaring one trivially-true step.
  The census does not prevent that — it makes it impossible to do silently.
- **DG-26 (Unwanted):** If a step's `argv[0]` is a **path** — it contains a
  separator, rather than being a bare name looked up on `PATH` — then the gate
  shall resolve it against that step's working directory and launch the absolute
  result. It shall never hand a relative executable to the operating system.

  **Provenance.** Found on 2026-08-19 by adopting `agentlab`, the first governed
  project since the plateau. `septacore init` emits
  `{"argv": [".venv/Scripts/python.exe", "-m", "pytest"]}`, and `run()` passed
  that string through unchanged. On Windows `CreateProcess` resolves a relative
  application name against the **parent** process's working directory and
  ignores the `cwd` argument, so the gate launched
  `SeptaCore/.venv/Scripts/python.exe` while its own header line printed
  `agentlab/.venv/Scripts/python.exe`. Eighteen collection errors for `pandas`,
  `pydantic` and `yaml` — every one present in `agentlab`'s environment and
  absent from SeptaCore's zero-dependency one.

  **This is DG-10 reached through the other door.** DG-10 resolves the
  interpreter for *built-in* steps. Nothing resolved it for *declared* ones, and
  `init` writes the relative form, which reads as correct.

  **The consequence is Windows-only and the defect is not.** On POSIX the child
  changes directory before `exec`, so a relative `argv[0]` resolves against the
  step's cwd and the same declaration behaves correctly. A test asserting *which
  binary ran* would therefore pass on a Linux runner against the unfixed code —
  a test that cannot fail, which is the class SPEC-0007 TR-10 exists to refuse.
  The verification is on the **resolution**: the argv the gate announces and
  launches must be absolute, on every platform.

- **DG-27 (Unwanted):** If a step's `argv[0]` is a path and no file exists at
  that location under the step's working directory, then the step shall report
  *could not measure*. The gate shall not fall back to a `PATH` lookup: a bare
  name may legitimately come from `PATH`, but a path somebody wrote down must
  not silently resolve to a different file somewhere else.


## Deliberate non-goals

The census reports; it does not veto. A rule that failed the gate whenever
some language lacked coverage would be unenforceable on a repository with a
vendored dependency, a generated file, or a language the operator has
deliberately excluded — and an unenforceable rule gets disabled, taking the
honest reporting with it.
