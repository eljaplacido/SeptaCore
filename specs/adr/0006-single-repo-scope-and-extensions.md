# ADR-0006: Single-Repository Scope, and the Extension Boundary

- **Status:** Accepted
- **Date:** 2026-08-11
- **Beads:** septa-59, septa-60, septa-61
- **Relates to:** ADR-0004 (per-plane language contract — corrected below),
  ADR-0005 (evidence from centralbrain)

## Context

A day of analysis produced a compose-across-repositories picture: SeptaCore
governs the repository, `solutionfactory` generates the blueprint,
`centralbrain` executes the run, `agentlab` measures, `observabilitystack`
observes. Each piece was real, and the composition was coherent.

It was also the wrong product. The operator's correction: **this must be a
single repository** covering blueprint through production, with the others as
optional extensions. Five repositories that must all be present for a daily
workflow is not a harness; it is an integration project, and it fails the
first time one of them is stale.

The blueprint agrees, and more directly than the correction claimed. Plane 1,
line 24, states the specification plane's job as *"enabling the orchestration
layer to compile high-level intent into deterministic, dependency-aware
implementation waves prior to any code generation."*

That sentence is blueprint generation, and SeptaCore has only its back half.
We built EARS specifications, ADRs, traceability and a dependency-aware bead
ledger — the *waves*. We never built intake, elicitation, or the compilation
of intent into requirements. `solutionfactory` is that front half, sitting in
another repository, and Plane 1 was never two planes.

## Decision

### The spine is one repository

SeptaCore covers the whole path in a single repository: **intake → blueprint
→ minimum viable harness → daily development → production**. A user clones
one thing and gets a working harness, whether the project is greenfield or an
existing repository being taken to production.

The tabula rasa case is not a separate product. It is the same pipeline with
an empty repository as input, and that is precisely the case an operator hits
first.

### Extensions are optional and out-of-tree

| Extension | Role | Why not in the spine |
| :--- | :--- | :--- |
| `agentlab` | Benchmarking and measurement of harness changes | 12 harness adapters and a 7,835-line benchmark corpus; needed to *decide*, not to *run* |
| `observabilitystack` | Cross-harness telemetry, monitoring, project management feed | A running service with Postgres; the harness must work with no service present |
| `centralbrain` | Isolated-run execution for OpenCode | One adapter, OpenCode-only; the spine must not acquire a shell dependency |

Each attaches through a declared seam and each is absent by default. **The
gate must be green with zero extensions installed** — anything else makes an
extension a dependency wearing a plugin's name.

### What is forked from solutionfactory, and what is not

Forked, because it completes Plane 1:

- `core/intake/` — parser and extractor: messy input to structured intent.
- `core/planner/task_breakdown.py` — the wave compiler. This is the missing
  link between an EARS specification and `.beads/issues.jsonl`, which already
  carries `deps` and computes dependency-aware readiness.
- `core/planner/architect.py` — architecture planning.
- `core/blueprint/agents_md_gen.py` — constitution generation, which must
  reconcile with an existing `AGENTS.md` rather than overwrite it.
- `core/blueprint/skills_gen.py` — skills generation into `.pi/skills/`.
- `core/classifier/disorder_handler.py` — this maps directly onto Article
  VIII's existing halt-on-Disorder rule, which currently has no mechanism.
- `core/classifier/` more broadly, in the use ADR-0005 explicitly preserved:
  artifact selection and refusal of ambiguous input, with a human in the loop
  and no model spend riding on the label.

Not forked:

- `core/llm/client.py` — SeptaCore has `LLMStrategy`; a second inference seam
  would violate the single-seam invariant that makes routing, compression and
  policy attachable in one place.
- `core/blueprint/iac_generator.py`, `iac_target.py`, `templates/azure-devops/`
  — Azure-flavoured infrastructure generation is project-specific and belongs
  behind a template seam if it returns at all.
- `core/observability/drift.py` — that is `observabilitystack`'s role.

### Correction to ADR-0004: the policy seam already exists, in Python

ADR-0004 concluded that Rego on OPA was *"the one genuine gap — there is no
policy evaluation point anywhere in the codebase"*, and recorded it as the
highest-value pre-trigger investment.

That conclusion was reached by looking only at this repository.
`solutionfactory` contains `core/policy/dsl.py` and `core/planner/guardian.py`
— a policy DSL and a guardian, in Python, with `config/policies.yaml` and
`config/quality_gates.yaml` beside them.

So the seam is not missing; it is unforked. **The Rego commitment is
withdrawn on the same grounds as the Rust one in ADR-0005:** a language was
pre-committed to a capability the operator had already implemented in Python.
Both errors share a cause — reasoning about the harness from inside the
harness — which is now the standing failure mode this project must design
against.

## Consequences

SeptaCore's scope grows deliberately, for the first time today. Everything
else this session removed work; this adds an intake and planning front end.
The justification is that Plane 1 was always one plane, and shipping half of
it forced a cross-repository dependency into the daily loop.

The extension boundary is the load-bearing constraint. It is stated as a
testable property rather than an intention: **with no extension installed,
`python scripts/check.py` must pass and the daily commands must work.** If
that ever stops being true, an extension has become a dependency and this ADR
has been violated.
