# SPEC-0016: The Delivery Sensor

- **Status:** Active
- **Date:** 2026-08-18
- **Beads:** septa-154, septa-155, septa-156
- **Traces to:** AGENTS.md Article VII (trunk-based delivery, micro-pull-requests),
  Article IX (defects become requirements),
  SPEC-0012 (the declared gate, DG-4 not-applicable, DG-7 the four values),
  SPEC-0015 (published figures, the regenerate-and-compare discipline),
  ADR-0008 (merge-worthiness is the primary metric)

## Motivation

**Every gate stage measures a snapshot. None measures flow.**

The seven built-in steps ask: does it lint, are the manifests capped, does the
map match the tree, do the published figures regenerate, is every requirement
named by an executing test, do the skills parse, does the suite pass. Each is a
property of the tree *as it stands*. `git` appears in `src/septacore` in exactly
three roles — resolving the governed root (`repo.py`), naming the repository for
telemetry (`telemetry.py`), and listing files for the census (`blueprint.py`).
**No stage reads a branch, a divergence, a commit age, or a merge.**

Article VII is therefore discipline with no mechanism, in the same bucket the
README already places Articles I, VI and VIII. It says work happens on
short-lived branches "merged within a day" and that `master` is "always
deployable and always green", and no stage has ever checked either.

**The motivating incident is not the one this specification was drafted against,
and the correction is the better argument.** The draft said a four-stream
checkpoint had sat unmerged for five days. That was false: the four streams had
already been split and merged as fifteen pull requests (#52 through #66). What
was actually true is worse and quieter -- the *checkout* was fifteen commits
behind `origin/master`, every local reading taken from it described a repository
state the project had left, and nothing in seven gate stages could see that
because none of them reads a remote ref.

A stale snapshot and an unmerged branch are the same blind spot from opposite
sides: in both cases the tree is not where the trunk is, and the gate reports
GREEN on the tree. The first sensor written for this specification found the
second case within a minute of being pointed at its own branch (septa-155).

**Breadth is the actionable signal, and that sets the design.** Age alone fires
on day two and is ignored, because by then nothing can be done about it without
a split. Breadth fires on day one, when splitting is still one command. And
breadth is what distinguishes a stale checkout from an active branch: a branch
cut from a stale trunk reports every specification the trunk has moved on since,
which is exactly how septa-155 surfaced.

A sensor that reports only *age* fires on day two and is ignored, because by then
nothing can be done about it without a split. A sensor that reports *breadth*
fires on day one, when splitting is still one command. This specification
therefore measures both and treats breadth as the actionable signal.

**Provenance, recorded because it is a third kind.** Every high-severity defect
this project has found came from outside it — from pointing the harness at a
foreign repository, or from an adversarial audit. This one came from the operator
asking why the harness had nothing to say about a rule it had written down
itself. That source is cheaper than the other two and should be used more.

## Decision: advisory, and the reason is a deadlock

The stage is **advisory by default, and DL-3 forbids shipping it blocking**. A
stage that goes RED because work is unmerged blocks the merge it is demanding,
and the only way out is to delete the stage. The four-value contract already has
the right slot: a growing divergence is a *regression*, not a failure.

Promotion to blocking is a per-project choice made on recorded readings, not an
argument. This is ADR-0002's evidence-gated promotion applied to a stage
rather than to a plane.

## Decision: the trunk is declared, never guessed

Which branch is the trunk is a fact about a project, not about git. `master`,
`main`, `trunk` and `develop` are all in use across the operator's portfolio.
The stage reads the trunk from `.septacore.json` and falls back to the remote
head; if neither resolves it reports *not applicable* rather than picking one.
Guessing a trunk is how a verdict becomes confidently wrong about somebody
else's repository (P-5).

## Requirements (EARS)

- **DL-1 (Ubiquitous):** The delivery stage shall report the working tree's
  divergence from the declared trunk: the number of commits ahead, the number of
  files those commits change, and the age in days of the oldest commit not
  contained in the trunk.

- **DL-2 (State-driven):** When the diverging commits change requirements
  declared in more than one specification, and no bead is named by all of them,
  the stage shall report **entangled** and name the specifications. This is
  Article VII's micro-pull-request rule measured across breadth rather than
  length: a change spanning four specifications is unreviewable at any size.

- **DL-3 (Unwanted):** The delivery stage shall not be blocking by default, and
  `builtin_steps` shall declare it `advisory`. A stage whose RED verdict is
  cleared only by the merge it is blocking is a stage that gets deleted.

- **DL-4 (Unwanted):** If the governed root is not a git repository, has no
  resolvable trunk, has no commit history, or is a detached or shallow checkout
  in which the trunk is unreachable, then the stage shall report **not
  applicable** and shall never raise. A repository the sensor cannot read is not
  a repository that fails.

**Deferred, and named rather than implied.** A fifth requirement — emitting
divergence age and entanglement onto the run's `evaluation.completed` event, so
that promotion to blocking is gated on readings rather than argument — belongs
here and is **not declared**, because `septacore.telemetry` does not exist on
the trunk. It arrives with whatever telemetry seam lands (septa-156); SPEC-0014,
which would have carried it, was removed from the trunk. Declaring a
requirement whose dependency is unmerged is the exact defect that kept the
traceability stage RED until SPEC-0014 was withdrawn, and repeating it inside the change that
criticises it would be its own kind of drift.

## Deliberate non-goals

This stage does not merge, push, open a pull request, or modify git state in any
way. It reads and reports. Anything that writes to a branch belongs to the
executor (SPEC-0017) and is gated on autonomy, not to a verification stage.

It does not measure review latency, CI duration, or anything requiring a
forge API. The trust boundary in `SECURITY.md` is that the gate executes
commands a repository declares; reaching a network service to grade delivery
would widen it for a metric nobody has asked for.

## Gaps and future work

- DL-2's entanglement test keys on requirement identifiers found in the changed
  files. A change that touches no specification and no test — a pure refactor
  across four subsystems — is invisible to it. The honest bound: this measures
  *specification* breadth, which is a proxy for review difficulty and not the
  thing itself.
- The threshold at which a divergence becomes worth reporting is currently a
  constant. Whether one day is the right number for a solo operator is exactly
  the kind of claim the deferred telemetry readings exist to settle, and it
  should not be defended until they exist.
