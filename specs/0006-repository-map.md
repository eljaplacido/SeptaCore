# SPEC-0006: Deterministic Repository Map

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-13, septa-17, septa-79
- **Traces to:** ADR-0003 (Level 1 quality anchors), SPEC-0002 (bounded
  core memory, whose cap discipline this reuses)

## Motivation

Measured twice, from two unrelated beads. Planning `septa-9`, the harness
proposed converting `beads.py` into a package, unaware that `memory.py` had
been a plain module supporting `python -m` since SPEC-0002. Planning
`septa-12`, it proposed `src/septacore/llm_strategy.py`, a file that does
not exist; the real module is `strategies.py`.

Both failures share one cause: `GenerativeCall` carries agent state but
nothing about repository layout. The agent reasons about a repository it
cannot see.

The blueprint's Level 2 answer is *repository structural mapping*. The
Level 1 answer, taken here, is a deterministic scan passed as bounded
context — no index, no daemon, no vector store.

A generated map that is allowed to go stale is worse than none, because it
misleads with authority. The gate therefore regenerates and compares, the
same way a formatter check works, so `llms.txt` cannot drift from the tree
it describes.

## Requirements (EARS)

- **RM-1 (Ubiquitous):** The map shall be computed deterministically from
  the filesystem, with no LLM involvement and stable ordering, so that
  identical trees render identical text.
- **RM-2 (Ubiquitous):** The map shall list every module under
  `src/septacore/` with the first line of its docstring as its purpose.
- **RM-3 (Ubiquitous):** The map shall list every specification and ADR
  under `specs/` by identifier and title.
- **RM-4 (Ubiquitous):** The map shall state the exact gate command and the
  ledger command, so a newly connected harness can act without guessing.
- **RM-5 (Ubiquitous):** The map shall be rendered to `llms.txt` at the
  repository root and tracked in Git, serving as the context anchor any
  agent harness reads on connect.
- **RM-6 (Unwanted):** If `llms.txt` does not match a fresh render, then
  the gate shall fail and name the command that regenerates it.
- **RM-7 (Ubiquitous):** The rendered map shall be capped at 4000
  characters and the gate shall fail if it exceeds the cap, because this
  text is injected into every generative call.
- **RM-9 (Unwanted):** If the governed root has no `src/septacore/`, then the
  map generator shall refuse and report *could not measure*, writing nothing.

  The renderer hardcodes this repository's shape: it scans `src/septacore/`,
  titles a section "Modules (src/septacore/)", and states as convention that
  "agents are typed dataclasses in `src/septacore/agents/`". Pointed at any
  other project it produced all of that with an empty module list and **exited
  0** — a file that describes a repository which does not exist, written into
  somebody's tree, and injected into every model call thereafter (RM-8).

  A generated map that is allowed to go stale is worse than none because it
  misleads with authority; a generated map that was never true is worse still.
  Generalising the map to arbitrary layouts is a feature, not a bug fix, and
  is tracked separately.

- **RM-10 (Unwanted):** If a module cannot be parsed, then the map shall fail
  naming the file, rather than summarising it as blank. A module that does not
  compile is a fact about the repository, and swallowing the error maps a
  broken tree as a healthy one.

- **RM-8 (Ubiquitous):** The rendered map shall travel on every
  `GenerativeCall` as a dedicated field, so agents plan against real
  filenames rather than plausible ones.
