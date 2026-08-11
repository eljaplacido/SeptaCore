# SPEC-0009: The NOOA Agent Kernel

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-31, septa-20
- **Traces to:** AGENTS.md Article II (NOOA predictable state execution),
  ADR-0003 (deterministic quality anchors), SPEC-0003 (the strategy that
  consumes a `GenerativeCall`)
- **Numbering:** SPEC-0008 is deliberately skipped; bead septa-19 reserved
  that identifier for the mutation gate before this specification existed.
  Renumbering would have falsified a bead rather than a document.

## Motivation

`src/septacore/agents/base.py` is the kernel through which every prompt,
every piece of typed state, and every byte of core memory passes on its way
to a third-party provider. It carried **zero EARS requirements**. Only the
two fields bolted on later — CM-6's core memory and RM-8's repository map —
were specified at all.

This was found by an end-to-end audit, and it matters for a specific reason
rather than a tidiness one. Article III says every change traces to a spec,
but the traceability gate (SPEC-0007) runs one direction only: spec to test.
Nothing looks for code without a spec, so the most load-bearing module in
the repository shipped unspecified and no gate stage could notice.

The consequence was measured. The mutation probe killed **1 of 7** injected
defects in this module. Sourcing the system prompt from the *method*
docstring instead of the *class* docstring — deleting the agent's identity
and its standing constraints from every call it will ever make — passed the
entire suite, because the only assertion was `"TDD" in call.system_prompt`
and the word "TDD" occurs in both docstrings.

A specification written by reading the implementation would faithfully
encode those defects. These requirements are therefore derived from
Article II and from what a caller must be able to rely on — not from the
current code — and where the two disagree, the code is wrong. **KN-6 was
such a disagreement: the one defect this specification exposed, closed in
the same landing.**

## Requirements (EARS)

### Prompt derivation

- **KN-1 (Ubiquitous):** The compiled `system_prompt` shall be the *agent
  class* docstring, normalized by `inspect.getdoc`. It shall never be
  sourced from the generative method's docstring. A substring assertion is
  insufficient evidence for this requirement, because the two docstrings
  share vocabulary; equality against the class docstring is required.
- **KN-2 (Ubiquitous):** The compiled `instruction` shall be the generative
  *method's* docstring, normalized by `inspect.getdoc`.
- **KN-3 (Ubiquitous):** The compiled `return_type` shall be the method's
  return annotation. Where a generative method declares no return
  annotation, the contract shall be `Any` rather than any concrete type,
  so an unannotated method degrades to "unconstrained" instead of silently
  claiming a shape the author never wrote.
- **KN-4 (Ubiquitous):** Bound arguments shall travel on the call, including
  parameters left at their declared defaults, so the payload states the
  arguments the method actually received rather than only those the caller
  named.

### Safety and fail-loud behaviour

- **KN-5 (Unwanted):** If a generative method is declared without a
  docstring, or with one that is empty or whitespace-only, then the kernel
  shall raise `TypeError` at class-definition time. A blank docstring is a
  blank prompt and must fail at import, not at inference.
- **KN-6 (Unwanted):** If a generative method is invoked while no strategy
  is bound, then the kernel shall raise `MissingStrategyError` **before any
  prompt is compiled**.

  The kernel compiled first at the time of writing. Because compilation
  calls `CoreMemory.render()`, an agent with no strategy and an oversized
  `MEMORY.md` reported a core memory overflow instead of the missing
  strategy, and prompt-compilation work was performed for a call that could
  not proceed. The diagnostic named the wrong fault, which is the failure
  mode Article VIII's halt-on-Disorder rule exists to prevent. Closed by
  septa-20/septa-31 in commit `b3af1af`, the same landing that added this
  specification; pinned by
  `test_kn6_missing_strategy_is_raised_before_the_prompt_is_compiled`.
- **KN-7 (Ubiquitous):** A bound strategy shall be used regardless of its
  truthiness. Only an absent strategy is an error, so a strategy object that
  defines `__bool__` or `__len__` falsily is still invoked.

### State discipline

- **KN-8 (Ubiquitous):** `snapshot_state()` shall contain every declared
  typed field except injected runtime collaborators (the strategy, core
  memory, and repository map), which shall appear neither in the snapshot
  nor anywhere in the compiled prompt except through their own dedicated
  fields (CM-6, RM-8).
- **KN-9 (Ubiquitous):** `generative_methods()` shall report exactly the
  methods marked `@generative`, so an agent's inference surface is
  enumerable without reading its source.

### Declared uncertainty (Article X)

- **KN-10 (Ubiquitous):** Every generative output contract shall carry a
  field in which the model declares what it does not know — the questions
  whose answers would change the result. The field shall be part of the
  type, so a model cannot return a confident answer without also returning
  the basis on which it is not confident.

  Prose asking a model to "flag uncertainty" is advice it may skip. A field
  on a frozen dataclass is a thing the decoder will refuse to build without.
  That is the difference between hoping for Socratic behaviour and typing it.

- **KN-11 (Unwanted):** If a generative method's declared return type
  provides no such field, then that is a defect in the contract rather than
  in the model, and the contract shall be corrected under Article IX.

  `TaskPlan` was such a contract: it obliged a plan, a failing test path,
  steps and a rationale, and nothing about what the plan depended on being
  true. Every plan it ever produced was therefore unconditionally confident
  by construction.

## Interpreter-conditional verification (measured)

KN-2 and KN-5 are load-bearing on some supported interpreters and dead code
on others, which was discovered while verifying that these tests actually
kill the defects they were written against.

CPython 3.13 strips docstring indentation at compile time. Measured on this
machine with the same function body:

| | `raw.strip() == getdoc.strip()` | `"""   """.__doc__` |
| :--- | :--- | :--- |
| Python 3.13.13 | `True` | `''` (falsy) |
| Python 3.11.15 | `False` | `'   '` (truthy) |

So on 3.13 `inspect.getdoc()` is redundant and the guard's `.strip()` is
unreachable, making both mutations **equivalent** — no test can kill them.
On 3.10-3.12 both are reachable and the tests kill them. Verified by running
the mutated suite under both interpreters:

```
KN-2 instruction from raw __doc__     3.13: SURVIVED   3.11: KILLED
KN-5 guard accepts whitespace-only    3.13: SURVIVED   3.11: KILLED
```

Two consequences, both binding:

1. **Neither `inspect.getdoc()` nor `.strip()` may be deleted as dead code.**
   `requires-python` is `>=3.10`, and on every version below 3.13 they carry
   the requirement. A mutation report from a 3.13 developer machine will
   name them as unreachable; that report is wrong.
2. **The mutation gate (SPEC-0008, bead septa-19) must run across the CI
   matrix, not only locally.** A single-interpreter mutation score produces
   false survivors, and the natural response to a false survivor — deleting
   the code it lands on — removes a guarantee on the other interpreter.
