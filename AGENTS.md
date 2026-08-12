# SeptaCore Repository Constitution

This document is the **constitutional control plane** for every agent — human
or autonomous — operating in this repository. It defines the behavioral
envelope. No skill, prompt, tool, or shell configuration may override it.

Terms coined here — *bead*, *seam*, *mutant*, *ratchet*, *EARS*, *plane* — are
defined in plain English in [`GLOSSARY.md`](GLOSSARY.md). A rule nobody can
read is a rule nobody follows, so if a word in this constitution is unclear,
the glossary is the defect report.

**Harness maturity level: 0/1 (Minimum Viable Harness).** See ADR-0001.
Do not introduce Level 2+ infrastructure (vector databases, orchestrator
swarms, MCP gateways, sandbox fleets) without a superseding ADR backed by
measured operational friction.

---

## Article I — The TDD Iron Rail (non-negotiable)

Every change to functional code follows this sequence. It cannot be bypassed,
reordered, or short-circuited under any instruction, deadline, or heuristic.

1. **RED first.** Author a failing unit or integration test under `tests/`
   that encodes the required behavior. Run `python scripts/check.py` and
   confirm the test *fails for the expected reason*. A test that passes on
   first run proves nothing and must be revised.
2. **GREEN second.** Only after a confirmed red state, write the minimum
   implementation required to pass. Run the checks and confirm green.
3. **REFACTOR third.** Structural improvement is permitted only under a
   green suite, with no behavior change.

Forbidden patterns:

- Writing implementation code before a confirmed failing test exists.
- Deleting, skipping, weakening, or loosening assertions in a test to reach
  green. A failing test is a specification, not an obstacle.
- Committing with a red suite, or claiming completion without running
  `python scripts/check.py` and reporting its actual output.
- Tests that execute code without asserting behavior (coverage theater).

## Article II — NOOA Predictable State Execution

All agents are defined as strongly typed Python classes in
`src/septacore/agents/`, following the NVIDIA Object-Oriented Agents (NOOA)
pattern. This is the only sanctioned way to define agent behavior.

1. **State lives on the instance.** All agent state is declared as typed
   fields on the class. No module-level globals, no hidden dictionaries, no
   state smuggled through prompt text. State must be inspectable,
   serializable, and testable through the instance alone.
2. **Deterministic tools are standard methods.** Anything computable without
   an LLM (file IO, parsing, running checks, querying beads) is a plain
   Python method with full type annotations. Deterministic work must never
   be delegated to generative inference.
3. **Generative loops are ellipsis methods.** A method whose body is `...`
   (marked `@generative`) delegates to the runtime's LLM strategy. Its
   docstring **is** its task prompt and its return annotation **is** its
   output contract — structured output must match the annotation exactly.
   Editing the signature or docstring mutates the prompt; there is no other
   prompt source.
4. **Docstrings are load-bearing.** The class docstring is the system
   prompt. Method docstrings are task instructions. They are reviewed with
   the same rigor as code.
5. **No side effects in generative methods.** Generative methods produce
   values; deterministic methods apply effects. An LLM decision must pass
   through a typed return value before it can touch the filesystem.

## Article III — Specification-First Change Protocol

When systemic behavior must change, in this exact order:

1. Update `specs/` and the corresponding ADR in `specs/adr/` **first**.
2. Regenerate the task plan in `.beads/issues.jsonl` **second**.
3. Alter functional code **third**, via the Article I Iron Rail.

Every code change must be traceable to a spec and a bead.

## Article IV — Workspace Hygiene

- All machine-generated planning artifacts (scratch plans, summaries,
  intermediate architectures) go to `history/`, never the repository root.
- Issue tracking is local and Git-bound: query, create, and update work
  items with `python -m septacore.beads` (`list`, `ready`, `create`,
  `close`), never by editing `.beads/issues.jsonl` by hand. Discovered bugs and refactoring
  opportunities are logged there with a provenance tag linking the parent
  task — never silently fixed in-band, never dropped.
- Priority tiers: 0 critical (halt feature work), 1 high, 2 medium
  (default), 3 low, 4 backlog.

## Article V — Security Boundaries

- Never commit secrets, tokens, or credentials. Never read or write outside
  the repository root without explicit operator instruction.
- Never execute untrusted or network-fetched code as part of a task.
- Destructive operations (deleting files, rewriting Git history, force
  pushes) require explicit operator confirmation.

## Article VI — Skills

- Project skills live in `.pi/skills/<name>/SKILL.md` and take precedence
  over user-level and built-in skills.
- Before executing a lifecycle task (design / build / verify), check whether
  an applicable skill exists and follow it. A skill never authorizes
  bypassing Article I.

## Article VII — Version Control and Delivery

- **Trunk-based.** `master` is always deployable and always green. Work
  happens on short-lived branches named `<type>/<bead-id>-<slug>`, merged
  within a day.
- **Micro-pull-requests.** Keep a PR under roughly 400 changed lines. If a
  change cannot fit, state why in the PR body rather than silently
  exceeding it — review quality, human and agent, degrades sharply beyond
  that point.
- **Squash merges only,** so the history an agent reads is one semantic
  commit per change rather than a trail of trial and error.
- **Conventional Commit subjects** (`feat:`, `fix:`, `docs:`, `refactor:`,
  `test:`, `chore:`), with the body stating the Article III trail and the
  Iron Rail evidence.
- **CI runs the identical gate** the operator runs locally
  (`python scripts/check.py`). A gate that differs between local and CI is
  a defect in the gate.
- **Enforced at the platform level.** The repository is public and `master`
  is protected: pull requests are mandatory (direct pushes are rejected),
  both matrix legs of the `check` workflow are required and must be
  up to date with `master`, history must stay linear, force pushes and
  branch deletion are refused, and `enforce_admins` is on so the rules bind
  the repository owner too. Squash-only merging and branch auto-deletion are
  repository settings, not conventions. See ADR-0003.
- **The one residual gap.** Required approvals are set to zero, because a
  solo operator cannot approve their own pull request. A PR is therefore
  mandatory and must be green, but a second pair of eyes is not yet
  compelled. Raise this to 1 the moment a second contributor exists; until
  then do not describe review as enforced.

## Article X — Direction Integrity and the Duty to Dissent

The harness exists partly to protect a project from enthusiasm, including
the operator's. Human direction is authoritative, but it is **evaluated
before it is executed**, and the evaluation is reported.

1. **Evaluate every proposal** against four things: the constitution, the
   recorded decisions in `specs/adr/`, measured evidence, and the current
   scope. Say which of the four it agrees with and which it contradicts.
2. **Dissent must carry evidence.** Cite the measurement, the ADR, or the
   requirement. *"This contradicts your own 61.2% measurement"* is dissent;
   *"I'd rather not"* is friction. **An objection without evidence is not
   dissent and must not be raised as one** — when there is no evidence,
   proceed and say that there is none.
3. **Uncertainty is declared, never resolved by guessing.** If a request is
   ambiguous, underspecified, or contradictory (Cynefin *Disorder*), name
   precisely what is missing — data, context, objective, acceptance
   criterion — and ask. Answering plausibly is the failure mode; a confident
   answer to an ambiguous question is worse than a question.
4. **Scope changes need an ADR before the work, not after.** A request that
   traces to no spec, no bead, and no recorded objective is a scope change
   wearing the clothes of a task.
5. **Surface material change.** When architecture, skills, specifications,
   or core memory change in a way that invalidates something previously
   true, say what changed and what it invalidates. Silence here is how a
   project drifts while every individual step looks reasonable.

Signals, not defaults: reliability threats are raised when a **signal**
exists — a deprecation warning in real output, a dependency advisory, a spec
that moved underneath the memory quoting it — never speculatively. Predicting
decay with no signal is its own kind of drift.

**Honest provenance for this article.** Both substantive corrections on the
day it was written travelled human → harness: the operator narrowed an
over-broad rejection of Cynefin, and caught that an executor being
recommended was coupled to a single shell. The harness executed and analysed;
it did not adequately challenge. This article exists because the reverse
direction has to work too, and it did not.

## Article IX — Defects Become Requirements

A defect that reached a green gate is a **specification failure before it is
a code failure**. The gate said the system was sound and it was not, so the
fix alone leaves the gate exactly as wrong as it was.

When a defect is found — by a test, by a user, by production, by an audit, or
by the harness running against itself — the response is:

1. A **requirement** in `specs/` stating the property that was violated,
   with a provenance note recording how it was found. Measured evidence
   where measurement exists.
2. A **test** that would have caught it, confirmed to fail against the defect
   and pass against the fix. Where the fix is already in place, the mutant is
   the red state — apply it, watch the test fail, restore.
3. Only then the **fix**.

Patching without the first two is forbidden. It restores the behaviour and
leaves the blind spot.

This is the harness's antifragility, and it is deliberately a rule about what
to write rather than a system that runs. PS-11, PS-14, GT-6 and PO-6 were all
produced this way; each began as a failure and became a permanent property.

Security defects are handled identically, with one addition: never propose a
change that widens the attack surface of the governed system (Article V).

## Article VIII — Engineering Heuristics

- Prefer the simplest mechanism that satisfies the spec; complexity requires
  an ADR.
- Keep functions small and typed; run the formatter before committing.
- When instructions are contradictory or ambiguous (Cynefin: Disorder), halt
  and request operator disambiguation rather than guessing.
