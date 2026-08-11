# SPEC-0002: Bounded Curated Core Memory

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-5
- **Traces to:** ADR-0002 (Level 1 activation), Blueprint Plane 3 (Hermes-style
  bounded core profiles)

## Motivation

Every generative call needs a constant, un-evictable anchor of project facts
and operator preferences. Because this content is injected into *every*
prompt, it must be hard-capped and the cap enforced deterministically in the
check gate — unbounded "always-on" context is how context rot starts.

## Data model

Two markdown manifests at the repository root:

- `MEMORY.md` — stable project facts and architectural rules. Cap: 4000 chars.
- `USER.md` — operator preferences and environment facts. Cap: 2000 chars.

Both optional; a missing manifest contributes nothing (no error).

## Requirements (EARS)

- **CM-1 (Ubiquitous):** Core memory shall consist of the bounded manifests
  `MEMORY.md` (max 4000 characters) and `USER.md` (max 2000 characters) at
  the repository root.
- **CM-2 (Ubiquitous):** `CoreMemory.render()` shall produce a single
  prompt block containing each existing manifest's content under a header
  naming its source file.
- **CM-3 (State-driven):** While a manifest file is absent, core memory
  shall omit its section and raise no error.
- **CM-4 (Unwanted):** If a manifest exceeds its character cap, then
  `validate()` shall report the violation (file, actual size, cap) and
  `render()` shall raise an error rather than inject oversized content.
- **CM-5 (Ubiquitous):** The check gate shall run the core memory validation
  (`python -m septacore.memory`) and fail RED on any violation.
- **CM-6 (Event-driven):** When an agent with bound core memory compiles a
  generative call, the `GenerativeCall` shall carry the rendered core memory
  block; agents without bound core memory shall carry an empty block.
- **CM-7 (Unwanted):** If a manifest named in the caps table is absent from
  the repository root, then the gate entry point shall fail and name the
  missing file.

  CM-3's tolerance of an absent manifest is a property of the *library* — an
  agent may legitimately bind partial memory, and tests construct empty
  roots. For the *repository*, an absent anchor is indistinguishable from an
  empty one: a gate enforcing only a ceiling reports GREEN for a harness
  whose always-on context has silently vanished. Measured, not hypothetical
  — running the gate in a directory with no manifests printed
  `[core-memory] GREEN - manifests within caps` and exited 0.
