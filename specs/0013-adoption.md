# SPEC-0013: Adoption

- **Status:** Active
- **Date:** 2026-08-12
- **Beads:** septa-94, septa-106
- **Traces to:** SPEC-0012 (the declaration this command writes),
  SPEC-0011 PO-13 (the declaration is what proves installation),
  ADR-0009 P-4 (adoption is one command), ADR-0009 Decision 4 (adoption is
  subtractive)

## Motivation

Adopting the harness into a project is currently a hand-build. The operator
must know the declaration schema, find the project's own verification command,
write JSON by hand, and get `requires` right — and a `requires` written as a
string rather than a list silently makes the step never run (septa-101).

The cost of getting it wrong is not a syntax error. It is a green line.

**What this command must not become is more interesting than what it must do.**
A generator that writes a constitution, a specifications directory, two memory
manifests and a skills folder into somebody's repository has not adopted the
harness into the project; it has adopted the project into the harness. Both
target repositories already carry an `AGENTS.md` written for other tools, with
real rules in it. Overwriting either would be the single most destructive thing
this codebase could do.

So the shape of this command is: **read a great deal, write one file, and
refuse rather than guess.**

## Requirements (EARS)

### What it acts on

- **IN-1 (Ubiquitous):** `init` shall act on the root resolved by PO-1 and
  print that root before reading anything, for the reason PO-10 prints it
  everywhere else — this command writes a file, and a write into the wrong
  repository must be visible before it happens rather than after.
- **IN-2 (Unwanted):** If the resolved root carries no governed marker, then
  `init` shall proceed anyway. PO-13's refusal must not apply to the one
  command whose purpose is to make a repository governed.

  This is a real ordering trap rather than a hypothetical one: PO-13 makes
  `.septacore.json` the proof of installation, and `init` is what writes it.
  A command gated on its own output can never run.

### What it may look at, and what it may not do

- **IN-3 (Ubiquitous):** Detection shall be read-only. `init` shall execute no
  command belonging to the governed project — no test suite, no build, no
  install, no package-manager sync — and shall reach every conclusion from
  committed configuration.

  Adoption is first contact. A command that runs a stranger's test suite to
  find out what it is has already done the thing the operator has not yet
  agreed to.

- **IN-4 (Ubiquitous):** `init` shall write at most one file,
  `.septacore.json` at the governed root, and shall create `.beads/issues.jsonl`
  as an empty file only when `--with-ledger` is given.
- **IN-5 (Unwanted):** `init` shall never create, modify, append to or truncate
  any pre-existing file — `AGENTS.md`, `CLAUDE.md`, `README.md`, `.gitignore`,
  `specs/`, `.pi/` or anything else. Both target repositories carry an
  `AGENTS.md` written for other harnesses, containing rules their authors rely
  on.

### The declaration it produces

- **IN-6 (Ubiquitous):** `init` shall look for the project's own verification
  command in a fixed precedence: a committed wrapper script (`scripts/verify.sh`,
  `scripts/check.sh`, `verify.sh`, `check.sh`), then `Taskfile.yml`, then a
  `Makefile`, then `package.json` scripts, and only then fall back to the
  canonical invocation of a tool the project has configured.
- **IN-7 (Unwanted):** `init` shall not emit a command it invented. Every
  `argv` shall be transcribed from a command the project already owns, or be
  the canonical invocation of a tool the project has configured in a committed
  file. A plausible command is worse than no command, because it will be run.
- **IN-8 (Ubiquitous):** The emitted bytes shall be a pure function of the
  repository's committed content — fixed key order, no timestamp, no username,
  no absolute path, no harness version — so two runs on the same tree produce
  the same file and a diff means something changed.

### The honesty rules

- **IN-9 (Unwanted):** If no emitted blocking step would be applicable, then
  `init` shall refuse and write nothing. A declaration *replaces* the built-ins
  (DG-1), so a vacuous one is strictly worse than no declaration at all: it
  converts DG-14's honest NOT MEASURED into a green line.
- **IN-10 (Unwanted):** If `init` cannot transcribe an honest declaration, then
  it shall refuse, exit `2`, and name what it could not do — never emit a
  partial declaration and leave the gate's other rules to catch the shortfall.

  `2` keeps DG-7's meaning: *could not measure*, here applied to the repository
  rather than to a step.

- **IN-11 (Event-driven):** When the file `init` would write already exists
  with byte-identical content, `init` shall write nothing, say so, and exit `0`.
- **IN-12 (Unwanted):** If the file exists with *different* content, then
  `init` shall write nothing, print what it would have written, exit `1`, and
  name `--force` as the only way through. Somebody's hand-tuned declaration is
  not a merge conflict to be resolved silently.
- **IN-13 (State-driven):** While `--dry-run` is in effect, `init` shall print
  the exact bytes it would write and create no file and no directory.

### What it tells the operator

- **IN-14 (Ubiquitous):** `init` shall print, for every emitted step, the file
  it was transcribed from, and shall print the language census beside the
  languages the emitted steps actually cover — so an operator can see what
  adoption did and did not buy before trusting a green line from it.

- **IN-15 (Ubiquitous):** When `init` derives a step from a tool whose exit
  contract is documented and stable, it shall emit that contract as an
  `exit_map`. A tool that distinguishes *tests failed* from *nothing ran* is
  telling the gate exactly what the four-value contract exists to carry, and
  dropping it collapses the verdict to binary at the moment the distinction
  matters.

  **Provenance.** Found on 2026-08-20 by replaying the gate over `agentlab`'s
  last 20 commits — the first defect from a governed project since adoption.
  **16 of 20 committed states could not be imported at all**: pytest exited 2
  with zero tests collected, and the gate reported `failed` for every one.
  Nothing was measured. `failed` says the suite ran and found the code wrong;
  the truth was that no suite ran.

  DG-8's importability probe cannot see this. It asks whether *the step's own*
  module imports — `pytest`, which does — not whether the code under test does.

  **This does not make the gate interpret.** DG-18 is explicit that the gate
  infers no contract it was not told, and that stays true. The knowledge belongs
  to `init`, which chose the tool and therefore knows its exit codes; writing
  them down is transcription in exactly the sense IN-6 and IN-7 already use for
  a project's own wrapper script. A tool `init` does *not* recognise gets no map
  and the existing advisory note instead.

  **Exit 5 is the important one.** pytest returns it for *no tests collected*,
  which is GT-6's zero denominator arriving through a tool's own exit code. A
  gate that calls that a failure has the sign wrong; a gate that called it a
  pass would be worse.

## Deliberate non-goals

`init` does not generate a constitution, specifications, skills or memory
manifests. ADR-0009 Decision 4 makes adoption subtractive: a project must never
be made to fabricate an artifact in order to get a verdict. Those stages become
applicable if and when the project chooses them.

It also does not validate that the incumbent command is *good*. If a project's
`verify.sh` is weak, wrapping it faithfully is still the right move — SPEC-0012
exists because two projects in this portfolio have better gates than SeptaCore's
built-ins, and replacing either would be a regression.
