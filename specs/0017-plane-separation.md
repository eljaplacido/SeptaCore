# SPEC-0017: Plane Separation — the certifier does not depend on the kernel

- **Status:** Active
- **Date:** 2026-08-20
- **Beads:** septa-160, septa-161
- **Traces to:** ADR-0006 (single-repository spine, extension boundary),
  ADR-0001 (zero runtime dependencies at Level 0/1),
  SPEC-0012 (the declared gate),
  SPEC-0015 (published figures, and what a figure with no producer must do),
  AGENTS.md Article II (the kernel), Article X (surfacing material change)

## Motivation

This repository contains two things that have been one package since the day it
was written, and two measurements have now told them apart.

**The certifier works.** AgentLab experiment 48 ran the gate as a judging arm
over 100 cells: false-green 0.000 and false-red 0.000, against a binary gate
that must take 0.500 in one column or the other on the same runs. The falsifier
this project staked the product on — *"false-green rate statistically level with
a binary gate"* — was not met. The bounds are the lab's own and are adopted
here: the corpus was built to contain the contrast, so what is shown is that the
third exit value is reachable and correctly placed, not how often real work
produces one; and no producer arm made any of the artifacts.

**The kernel's deficit was retracted while this specification was open, and the
retraction is why the requirement below rests on neither measurement.**

The draft of this section cited experiment 50 -- five arms, 100 cells, `pi_bare`
0.650 against the whole payload at 0.200 -- as establishing that the deficit lay
in the document SeptaCore sends. Experiment 51 retracted it, along with 45 and
49. The check that produced the deficit accepted one of seventeen hedging words,
and across all 100 cells **every** run that failed it had a populated
`open_questions` containing genuine questions. It scored phrasing, not the
behaviour. Corrected: septacore 0.650, `pi_payload` 0.800, `pi_bare` 0.800,
5/2 discordant, **p = 0.453 and adequately powered** -- a real null rather than
an underpowered one.

A residual survives and is small: on the behaviour itself, septacore is silent
3/20 against `pi_bare`'s 0/20. The direction of the original claim holds; the
magnitude collapses from a published ~40 points to at most ~15, which needs
roughly 106 pairs to resolve and had 20.

**So there is no measured case against the kernel, and this specification does
not need one.** The reason that survives both the result and its retraction is
the plain one: a certifier that imports the kernel cannot be installed without a
model client. `septacore init` writes one file and promises a project no new
dependencies, and that promise is false the moment the package it installs
contains an inference seam.

That reason was written into the draft as the one that would survive if the
measurements were overturned. They were, three days later, and it did -- which
is the whole argument for stating a decision's load-bearing reason separately
from its most impressive one.

## The edge this specification cuts

The import graph of `src/septacore` is otherwise clean. `gate`, `traceability`,
`mutation`, `skills`, `beads`, `adopt`, `blueprint`, `telemetry`, `repo`,
`memory` and `repomap` have no kernel dependency at all. There is exactly one
certifier module that reaches into the kernel:

```
figures  ->  agents.triage        # to compute `system_prompt.ceiling`
```

`_system_prompt_ceiling` imports `TriageAgent` to measure the length of its
docstring. One figure, one import, and it is the whole of the coupling in this
direction.

## The edge this specification does NOT cut yet

The other direction — `agents/base -> memory, repomap` — is what renders core
memory and the repository map into the payload. Cutting it is **SP-2**, and it
is deliberately absent from this specification's requirements (septa-161).

Two reasons, and the second is the binding one:

1. It withdraws **CM-6** and **RM-8**, which declare that the rendered core
   memory block and the rendered map are injected. Retiring two live
   requirements on evidence is an ADR, not a refactor.
2. **It moves the document that is still under measurement.** Experiment 50's
   ablation is retracted, but the residual it left is not: septacore silent 3/20
   against 0/20 needs roughly 106 pairs and has had 20. Changing the payload
   while that question is open invalidates the pin and makes any follow-up
   compare against a moved target -- which is exactly what AgentLab's
   `harness-changed-mid-experiment` check exists to catch. The retraction
   narrowed the question; it did not close it, and the harness must not move
   underneath the run that closes it.

## Requirements (EARS)

- **SP-1 (Unwanted):** No module in the certifier set shall import any module in
  the kernel set, at module scope or inside a function. The gate shall fail on a
  violating import graph and shall name the importing module and the module it
  imports.

- **SP-2 (Ubiquitous):** The certifier set and the kernel set shall be declared
  as data in one place, and every module under `src/septacore` shall belong to
  exactly one of them. A module in neither is a boundary nobody decided, and the
  stage shall fail rather than assume.

- **SP-3 (Ubiquitous):** The certifier shall reach a verdict with the kernel
  package absent from the environment. Every command the gate runs shall import
  only certifier modules.

- **SP-4 (Unwanted):** When a published figure's producer lives in the kernel,
  `FIGURES.md` shall record the row as **producer absent** rather than a value,
  and the figures stage shall stay green. A missing producer is not a stale
  figure (SPEC-0015 FG-3).

## Deliberate non-goals

This specification does not split the distribution into separate installable
packages. It establishes and enforces the boundary inside one tree, which is
what makes a later split mechanical rather than exploratory. Publishing
`septacore-core` and `septacore-kernel` as separate artifacts is a packaging
decision with its own ADR, and it should be made against a boundary that is
already proven to hold rather than one asserted in a changelog.

It does not remove the kernel, deprecate it, or express a view on whether a
generative kernel should exist. That question is open on the operator's side and
this specification is correct under either answer — which is the property that
made it safe to write before the answer arrives.

## Gaps and future work

- SP-1 is a static import scan. A certifier module could still reach the kernel
  through `importlib` with a computed name, and the stage would not see it. That
  is the same defeat mode SPEC-0007 states for TR-10 and it is accepted for the
  same reason: the evasion has to be written on purpose and reads as evasion.
- The `system_prompt.ceiling` figure loses its producer under SP-4. It was the
  only published figure describing the payload, so the payload's size becomes
  unpublished until the kernel side declares its own figures. That is a real
  loss and is preferred to the alternative, which is a certifier that cannot be
  installed without a model client.
