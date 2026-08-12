# Contributing

This project has an unusually strict process. It is short, it is enforced by a
command rather than by review, and it exists for one reason: **the whole point
of this repository is that a green result means something.** A contribution
that weakens that is worse than no contribution.

New to the vocabulary? [`GLOSSARY.md`](GLOSSARY.md) defines every coined term
in plain English.

## The five-minute version

```powershell
git clone https://github.com/eljaplacido/SeptaCore
cd SeptaCore
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python scripts\check.py        # must be GREEN before you start
```

Then, for any change to functional code:

1. **Write a failing test first.** Run the gate. Confirm it fails *for the
   reason you expect*.
2. **Write the smallest code that passes it.** Run the gate. Confirm green.
3. **Refactor only under green.**

A test that passes the first time you run it proves nothing and must be
revised. This is [`AGENTS.md`](AGENTS.md) Article I, and it is not negotiable —
not for a one-line fix, not for a typo in a code path, not for you, not for me.

## Before the code: a requirement

Every behaviour in this repository is a numbered requirement in `specs/`, and
the gate fails if any requirement is not named by a test.

So the order is **specification first, then a work item, then code**:

1. Add or amend a requirement in `specs/`, in EARS form. Four sentence shapes:
   *Ubiquitous* (always), *Event-driven* (when X), *State-driven* (while X),
   *Unwanted* (if X goes wrong then). One checkable claim per requirement.
   Give it an id: two letters for the specification, then a number — `DG-25`.
2. Log a work item: `septacore create --type bug --title "…" --provenance "…"`.
   Provenance is mandatory and means *what caused this to exist* — a measured
   failure, an audit, an operator report. Never edit `.beads/issues.jsonl` by
   hand.
3. Then write the failing test, then the code.

**Name the requirement in the test.** The convention is
`def test_dg25_a_top_level_array_is_refused(...)`. The traceability stage reads
test *names and docstrings* only — a requirement mentioned in a comment or a
module docstring is not covered, and the gate will say so.

Writing an id in a test docstring **is a claim that the test verifies it**. Do
not name an id you are only discussing.

## Why a requirement, and not just a fix

A defect that got past a green gate is a **specification failure before it is a
code failure**: the gate said the system was sound and it was not, so the patch
alone leaves the gate exactly as wrong as it was. That is Article IX, and it is
the rule this project is built around.

If the fix already exists and you cannot watch a test fail naturally, break the
code on purpose, watch the test fail, and restore it. That is the honest
substitute for a red state, and it is how most of this repository was written.

## Pull requests

- **Branch:** `<type>/<work-item>-<slug>`, e.g. `fix/septa-127-ledger-locking`.
- **Small.** Under roughly 400 changed lines. If it cannot be, say why in the
  body rather than exceeding it silently — review quality degrades sharply
  past that point, for humans and agents alike.
- **Conventional Commit subject:** `feat:`, `fix:`, `docs:`, `refactor:`,
  `test:`, `chore:`.
- **The body states the trail**: which requirement, which work item, and the
  evidence that the test failed first. Copy the actual gate output; do not
  describe it.
- `master` is protected. Both CI legs must pass. Squash merge only.

## What the gate checks

`python scripts/check.py` runs six steps and is the only oracle:

| Step | Fails when |
| :--- | :--- |
| lint | `ruff` finds anything |
| core memory caps | `MEMORY.md`/`USER.md` are missing or over their size caps |
| repo map freshness | `llms.txt` differs from a fresh render — run `septacore map --write` |
| spec traceability | a requirement id is named by no test |
| skill integrity | a skill is malformed or cites a command that does not exist |
| unit tests | pytest fails |

Two more commands you should know:

- `septacore check --dry-run` — print what each step *would* run, execute
  nothing.
- `septacore mutants` — apply the declared catalog of deliberate defects to the
  gate's honesty rules and check that each rule's own tests notice. It is not
  part of the gate (it costs a pytest run per mutant) and runs as its own CI
  job. **If you change a rule in `src/septacore/gate.py`, run it.**

## If you add an honesty rule

Rules about what the gate may claim are the load-bearing part of this project.
When you add one:

1. Write the requirement with the **measured failure** that motivated it. Every
   `DG-*` requirement names a real observed defect; a requirement with no story
   is a preference.
2. Add a mutant to the catalog in `src/septacore/mutation.py` — the obvious
   wrong implementation of your rule — and confirm it is killed.
3. If the mutant is *equivalent* on some platform (a Windows-only shim, a
   case-insensitive filesystem), declare `platforms` on it rather than deleting
   the guard. A false survivor deletes a guarantee that holds elsewhere.

## What is out of scope

Read [ADR-0009](specs/adr/0009-the-plateau.md) before proposing a large
feature. The project has a deliberate stopping rule, and several capabilities
were **removed on measurement** rather than deferred — epistemic routing,
context compression, and two language pre-commitments. Reopening one needs new
measurement that beats the recorded baseline, not an argument.

The same ADR says a harness change should carry **provenance from a governed
project**: something that broke while using it on real work. A defect imagined
while reading the source is welcome as a low-priority work item, and will wait
for something real to push back.

## Code of conduct

Be straightforward and assume competence. Disagreement is welcome and should
carry evidence: *"this contradicts the 61.2% measurement in ADR-0005"* is an
argument; *"I don't like it"* is not. Harassment of any kind is not tolerated,
and the maintainer will remove it without discussion.
