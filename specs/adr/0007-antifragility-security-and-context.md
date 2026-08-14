# ADR-0007: Antifragility, Security, Context Discipline, and Delivery Targets

- **Status:** Accepted
- **Date:** 2026-08-11
- **Beads:** septa-64 … septa-68
- **Relates to:** ADR-0006 (single-repo spine, extension boundary),
  ADR-0005 (evidence over aspiration), SPEC-0010 (gate contract),
  SPEC-0011 (portable operation)

## Context

Four requirements were added to the roadmap, each with the same constraint
attached: *none of these should add complexity or operational overhead where
it is not needed.* That constraint is the deciding one throughout, and it is
why three of the four resolve to something smaller than they first appear.

## 1. Antifragility — already operating, not yet mechanised

The principle asked for is that negative signals cause the harness to
re-evaluate itself. **This is the best-evidenced property the project has**,
and every significant improvement in its first two days came from a failure
rather than a plan:

| Negative signal | What it produced |
| :--- | :--- |
| Mutation probe scored 24.5% behind a green gate | 8 confirmed gaps closed; assertion strength became a measured property |
| A live call hung 9 minutes with zero bytes | PS-14 — Pi blocks on open stdin; every unattended call was broken |
| Three stages printed GREEN over an empty tree | GT-6 — a zero denominator is NOT MEASURED |
| `C:\Users` turned out to be a Git working tree | PO-6 — resolution must not escape into an enclosing repository |
| A blueprint figure contradicted the operator's own data | ADR-0005 — four capabilities cancelled on evidence |

The honest gap: **this is agent-dependent, not mechanised.** Each of those
became a requirement because someone noticed and wrote one. The pattern is
real and repeatable — a defect becomes an EARS requirement, a test that would
have caught it, and a provenance note recording how it was found — but it is
a habit rather than a rule.

**Decision: promote the habit to Article IX.** A defect that reaches a green
gate is a specification failure before it is a code failure, so the response
is a requirement and a test, never only a patch. That is cheap, adds no
machinery, and is the exact opposite of operational overhead — it is a rule
about what to write, not a system to run.

What is *deliberately not* built: automated self-modification loops. Plane 7
remains absent, and the SRR evaluation chamber stays deferred. Antifragility
here means *failures become permanent tests*, not *the harness rewrites
itself*.

## 2. Security — mechanism, not more prose

Article V has existed since day one and forbids committing secrets, executing
untrusted code, and unconfirmed destructive operations. An audit found it,
along with Articles I, VI and VIII, enforced by **nothing**.

That is not theoretical. During this session a live API key was placed in the
repository root, **untracked but not ignored**, while `git add -A` was in
routine use — one command away from disclosure on a public repository. It was
caught by attention.

**Adopted now, at zero marginal cost:** GitHub secret scanning, push
protection, and Dependabot security updates were all *disabled* on this
public repository despite being free. They are now enabled. Push protection
in particular is the mechanism Article V always described.

**Adopted as the model for the rest:** the OWASP Agent Security Regression
Harness — executable abuse-case scenarios with policy assertions and
machine-readable results, vendor-neutral and code-first. It is a *regression*
harness, which is precisely the right shape: it does not claim a system is
secure, it prevents known failure classes from returning. Under ADR-0006 it
attaches as an **extension**, not as spine.

**Trigger:** an agent obtaining write credentials, or an MCP integration
being added. Both are the conditions under which agent-specific abuse cases
stop being hypothetical.

**The standing rule, effective immediately:** the harness must never propose
a change that widens the attack surface of the system it governs, and a
security defect it discovers is handled under Article IX like any other —
requirement, test, fix — not patched quietly.

## 3. Context and memory — the lever is relevance, not compression

Compression was measured in this stack at a **0.9–1.4% compressible share**
(n=93), with a live incident where firing corrupted the prompt (ADR-0005). So
algorithmic compression is not the answer here, and recursive self-learning
compression is Level 3/4 machinery with no measurement behind it.

But the underlying concern is right, and the actual numbers point somewhere
better. Measured on a real compiled call:

| Component | chars |
| :--- | :--- |
| Class docstring — the actual task | 417 |
| Core memory (`MEMORY.md` + `USER.md`) | 3,325 |
| Repository map (`llms.txt`) | 2,462 |
| **Total system prompt, every call** | **~6,200** |

**Correction, 2026-08-13. That table describes no commit in this repository's
history, and it is kept above rather than overwritten because the correction is
the finding.** Its 3,325 was the core-memory figure from *nine commits earlier*
(last true at `25ad8a4`); its 2,462 was the map figure from the *immediately
preceding* commit (`76b84f1`). Spliced together at `c7ba663`, where this ADR was
written, the real rendered system prompt was **7,153**. It also mislabels the
417: per `SeptaAgent._compile_call` in `src/septacore/agents/base.py` the
**class** docstring is the agent *identity* and the **method** docstring is the
task, so the actual task
was 367 chars at `c7ba663`, is 1,057 today, and does not travel in the system
prompt at all — it travels in the payload. ADR-0008 then copied `~6,200` **six**
commits later at `f4b1d5b`, where the truth was 7,329, and bead septa-66 carries
it as provenance to this day. A figure nobody recomputes is a claim, not a
measurement, and this one propagated to three further documents before anyone
checked it.

*Every figure in the paragraph above was re-derived on 2026-08-13, by checking
each named commit out into a detached `git worktree` and rendering
`render_system_prompt` there. Rendered lengths: 5,877 at* `25ad8a4` *(core
3,325, map 2,131), 7,074 at* `76b84f1` *(map 2,462), 6,986 at* `414b522`*, 7,153
at* `c7ba663`*, 7,329 at* `f4b1d5b`*, 8,262 at* `4df24cc`*. Instruction length
367 at* `c7ba663`*, 1,057 from* `f4b1d5b` *on. Distances from*
`git rev-list --count`*:* `25ad8a4..c7ba663` *= 9,* `76b84f1..c7ba663` *= 1,*
`c7ba663..f4b1d5b` *= **6**. The previous revision of this paragraph said "four
commits", which was itself an uncomputed number inside a correction about
uncomputed numbers.*

Re-measured on 2026-08-13 for `TriageAgent.plan_task` on `septa-32`, by
rendering both prompts without invoking Pi, **from a named repository root**
(`C:\Users\35845\SeptaCore`) rather than from a temporary directory:

| Component | chars | which file Pi receives it in |
| :--- | ---: | :--- |
| Class docstring — agent identity | 417 | system prompt |
| Core memory (`MEMORY.md` + `USER.md`) | 4,891 | system prompt |
| Repository map (`llms.txt`) | 2,950 | system prompt |
| **Total system prompt** (`render_system_prompt`) | **8,262** | `--system-prompt` |
| Method docstring — the actual task | 1,057 | payload |
| Arguments block — the serialized bead | 358 | payload |
| Agent-state block (**path-dependent — see below**) | 110 | payload |
| Output contract (`describe_type`) | 158 | payload |
| Headings and scaffold | 135 | payload |
| **Total payload** (`render_payload`) | **1,818** | `@payload` |
| **Total injected per call** | **10,080** | both |

The 8,262 is the rendered string; the components sum to 8,258, and the four
missing chars are the two `\n\n` joins in `render_system_prompt`.

**Correction, 2026-08-14 — three of these eleven rows were false at the commit
this table warrants.** The output contract read `178`, the payload `1,838` and
the total `10,100`. Those are the *post*-PS-19 values, and PS-19 landed **after**
`4df24cc`: re-rendered in a detached worktree at that commit, `describe_type`
returns [reading: septacore/output-contract-chars@2026-08-13](../../FIGURES.md),
`render_payload` from the named root returns
[reading: septacore/payload-chars@2026-08-13](../../FIGURES.md), and the total is
[reading: septacore/injected-chars@2026-08-13](../../FIGURES.md) — which is the
number this same ADR prints correctly, as `10,080`, one section further down.
One document held two values for one quantity, 150 lines apart, and the document
was this one. That is the fifth of the seven defects catalogued in SPEC-0015 and
the only one found by *re-rendering at the pinned commit*, which is the mechanism
SPEC-0015 defers and names as deferred.

**Every figure in this table is a reading at commit `4df24cc`, and "portable"
below means path-independent, never time-independent.** That sentence was bolded
here while three of the rows above it were false, so read it as a claim under
test rather than a warranty: nothing in the gate re-renders a past commit. Nothing in the system
prompt depends on *where* the measurement was taken — but all three of its
components are tracked files, so the total moves whenever `MEMORY.md`, `USER.md`
or `llms.txt` does, and `llms.txt` is regenerated by the gate against the tree.
Re-rendering the snippet below in an uncommitted working tree one day later
already gave a different total. This table is therefore a commit-pinned record,
not a constant: `README.md` and `ARCHITECTURE.md` used to restate it as a live
figure and no longer publish any number for it, because the snippet is cheap and
a restated character count has never once stayed true.

**The payload is not, and the previous revision of this table published it as
though it were.** `TriageAgent.repo_root` is typed state, `snapshot_state()`
serializes it, and `render_payload` embeds that block — so the agent-state block
is 83 chars of scaffold plus the JSON-escaped repository path, and the payload is

```
len(render_payload) == K + len(json.dumps(str(repo_root))) - 2
```

**`K` is deliberately not a numeral here, and the deletion is the third
correction this section has needed.** This paragraph published
`K == 1811` in the present tense with no producer and no date. Rendered by the
snippet below in a detached worktree at `4df24cc`, `K` is
[reading: septacore/payload-constant@2026-08-14](../../FIGURES.md).

**The sentence that stood here was itself a false universal, and that is the
fourth correction** (`septa-150`). It read *"1,811 is true of no tree at all,
having been derived from the 1,838 that failure 5 records as false at the commit
it warranted."* The derivation half is right: `1838 − 29 + 2 = 1811`, computed
from a payload figure that was already recorded as false. The universal half is
not. On 2026-08-14 the snippet below was run in a detached worktree at every
commit from `4df24cc` to the tip of the `septa-131` stack, and `K` is:

| Commits | `K` | What moved it |
| :--- | ---: | :--- |
| `4df24cc` … `d9d3277` | 1,791 | — |
| `b76881c`, `d804243` | **1,811** | PS-21: the rendered contract states every type parameter |
| `01fa7d3` | 2,166 | PS-24: a purpose sentence on each of `TaskPlan`'s five fields |

So 1,811 is not true of no tree. It is exactly `K` at two commits of the very
stack that shipped the sentence denying it — a number reached by bad arithmetic
over a false figure, made true by a later change, and falsified again one commit
after that. Three values, one thirteen-commit stack, and no arithmetic error
among the three.

That is what the false universal was reaching for and overshot: `K` is a constant
of *one method against one bead*. It moves with `TriageAgent.plan_task`'s
docstring, with the serialized bead, and with anything that changes what
`describe_type` renders. Stating that requires naming the trees measured and the
commits they were measured at — fourteen commits were rendered and every other
tree in the world was not, while *"true of no tree at all"* claims both. **Do not
quantify over what you did not enumerate.**

So this ADR states the identity and names the command, and publishes no value of
its own. Where a value is needed as evidence it is a dated reading with its
source, never a sentence here.

**The three-roots table that stood here is deleted rather than recomputed, for
the reason septa-145 records.** It published `C:\x` at 1,816, this root at 1,838
and a 60-character worktree at 1,877 over an escaped-path column of 5 / 27 / 66
— and `1,811 + 66 - 2 = 1,875`, not 1,877, so the table contradicted its own
identity in its own last row. Recomputing it would publish three more numerals
with the same lifetime as the last three. Run the snippet from the roots you
care about instead; it takes one line and invokes no model.

That table is also the whole of the disagreement this ADR used to have with
`specs/0003-pi-strategy.md`. The ADR published a 216-char agent-state block and
a 1,924-char payload; the spec published 1,818. Both were the same call against
the same renderer. The spec measured from `C:\Users\35845\SeptaCore`, whose
escaped path is 27 chars; this ADR measured from a worktree whose escaped path
was 133 (216 − 83), and that same `K` plus 27 and plus 133 reproduces the two
exactly.
Neither number was wrong; **the quantity was**, because it encoded the length of
a directory name. A measurement that changes with the working directory is not a
measurement, so what is published now is the invariant, the root it was taken
from, and the command that reproduces it:

```python
# python, from the repository root, with src/ importable
from pathlib import Path
from septacore.agents.triage import TriageAgent
from septacore.beads import BeadsLedger
from septacore.memory import CoreMemory
from septacore.repomap import RepoMap
from septacore.strategies import PiStrategy

root = Path.cwd()
bead = next(b for b in BeadsLedger(path=root / ".beads" / "issues.jsonl").ready()
            if b.id == "septa-32")
agent = TriageAgent(repo_root=root, core_memory=CoreMemory(root=root),
                    repo_map=RepoMap(root=root))
call = agent._compile_call(type(agent).plan_task, {"bead": bead})
strategy = PiStrategy(repo_root=root)
print(len(strategy.render_system_prompt(call)),   # path-independent
      len(strategy.render_payload(call)))         # moves with the root
```

*Those two comments carried the numerals `8262` and `1838` until 2026-08-14.
They are not part of the commit-pinned table above — they told the reader what
the command prints, in the present tense, and they were both false in the tree
that shipped them (8,374 and 1,818). A stale figure inside the command written
to replace stale figures is the one place it must not appear, so the comments
now name the property rather than the value.*

The payload also moves with the ledger, for a reason that is a property of the
call rather than of the environment: its arguments block is the serialized bead,
so the same method renders a different payload for every bead `ready()` returns.
**No span is published for it.** The three numerals that stood here — a low, a
high and a count of beads, qualified only as "in this working tree" — named no
state anything can re-render, and all three were false in the tree that shipped
them. `ready()` is recomputed from a ledger that moves several times a session,
so any replacement would have the same lifetime. Run the snippet above across
`BeadsLedger(path=root / ".beads" / "issues.jsonl").ready()` for today's span.
The point figures above are for `septa-32`.

### Four denominators, named, because they are four different quantities

The temptation is to publish one "fixed share". There is no such number. What is
fixed depends on which bytes you are asking about, and the honest answer is a
labelled list rather than a single percentage:

| Question | Fixed | Denominator | Share |
| :--- | ---: | ---: | ---: |
| Of the **system prompt**, how much is anchor rather than agent identity? (core memory + map / rendered system prompt) | 7,841 | 8,262 | **94.9%** |
| Of **system prompt + task instruction**, how much never changes? (identity counted as fixed — the README's convention) | 8,258 | 9,315 | **88.7%** |
| Of **everything Pi receives**, how much is the system prompt? | 8,262 | 10,080 | **82.0%** |
| Of **everything Pi receives**, how much is byte-identical on every call of this method? | 9,722 | 10,080 | **96.4%** |

Rows one and two are portable. Rows three and four are not: their denominator
contains the payload, so it moves with the repository path. The shares are quoted
to one decimal because the third digit is a directory name.

**Corrected 2026-08-14 with the table above.** Rows three and four read 81.8% and
96.5% over a denominator of 10,100 that was false at the pinned commit; they are
recomputed here over 10,080, which is arithmetic over three measured quantities
(8,262, 10,080 and the 358-char arguments block) and nothing else. The previous
revision also stated the third row as *"82.0% from `C:\x` and 81.5% from a
60-char worktree"*. Those two are **deleted rather than recomputed**: they derive
from the three-roots table below, whose own escaped-path column does not
reconcile with its own payload column (`septa-145`), and a percentage derived
from inputs that disagree with each other is the defect this ADR exists to
record, not a figure.

The two documents differ deliberately and the difference is definitional: this
section excludes the 417-char class docstring from "fixed" because it is the
agent's identity rather than its anchor, and the README includes it because from
a token-budget standpoint it is injected unchanged on every call. Both are
correct about different questions. Neither number is adjusted to make them agree.

The last row is the one the decision rests on. **Only the 358-char arguments
block genuinely varies per task — 3.5% of everything injected.** The method
docstring is 1,057 chars of instruction, but it is the same 1,057 chars on every
call of `plan_task`, so it is fixed cost, not variance. The previous revision of
this section published "468 chars — 4.6%". No arrangement of the components in
the table above yields 468, and no command in this repository produces it; how
it was arrived at is not recoverable, which is itself the disqualifying fact.
Measured, the varying block is 358 chars, so 468 overstated per-task variance by
**31%** of the true value. At the measured ratio the lever is not
compressing what is injected — it is not injecting what is not needed. A
structural task needs the repository map; a one-line fix does not. The conclusion
survives the correction under every denominator, which is the reason to state it
and not a defence for having published a number that was never measured.

### The output contract did not state the contract — found here, fixed since

Measured at `4df24cc`, `describe_type(TaskPlan)` rendered the whole output
contract in 158 chars, and two of its five fields arrived at the model as:

```
- `steps`: tuple
- `open_questions`: tuple
```

The annotations are `tuple[str, ...]`. **The element type was never stated.**
`describe_type` rendered a parameterised generic by its `__name__`, which for
`tuple[str, ...]` is `tuple`.

This is recorded here because it changes the *interpretation* of a number this
project has published elsewhere: contract violations counted against the decoder
cannot all be decoder defects when the contract the model was shown did not
contain the constraint it violated. A provenance note reading "the model
returned dicts where `tuple[str, ...]` was declared" is describing something
that was declared in the source and not in the prompt. How the count splits
between the two causes is unmeasured, and this ADR does not guess at it.

**What was owed, and what closed it.** Under Article IX this needed a
requirement in `specs/0003-pi-strategy.md` with a provenance note and a test
confirmed to fail before the fix. The revision of this ADR immediately before
this one still read *"what is owed and not yet delivered"* — in a changeset that
had already delivered it, which is the same class of defect as the paragraph it
was written to prevent, one iteration later. It is closed:

- **PS-19** requires the rendered contract to state every type parameter of a
  parameterised annotation, and **PS-21** bounds the recursion so a
  self-referential annotation terminates. Both are in
  `specs/0003-pi-strategy.md` with provenance, and both are counted by
  `python -m septacore.traceability`. That stage's ratio is
  [figure: traceability.verified](../../FIGURES.md) of
  [figure: traceability.declared](../../FIGURES.md).

  **Correction, 2026-08-14.** This sentence read *"which reports 153/153
  verified"*, in the present tense, from the day it was written. It was
  [reading: septacore/traceability@2026-08-13](../../FIGURES.md) at `4df24cc`
  and it is the pair of figures above today; 153/153 was true at no commit
  examined. This is the fourth of the seven defects catalogued in SPEC-0015, and
  it survived three remediation rounds inside the ADR written to record the
  first one — which is the whole argument for a producer rather than a habit.
- `describe_type(TaskPlan)` now renders `steps` and `open_questions` as
  `tuple[str, ...]`.

**The cost, measured once and stated with its denominator.** The contract goes
158 → **178** chars, `+20`. Against the system prompt that is **exactly zero**,
because `describe_type` is reached from `render_payload` and never from
`render_system_prompt`. Against the payload it is **+1.10%** of the 1,818 chars
that payload rendered before the fix — the figure `specs/0003-pi-strategy.md`
publishes, and the same measurement, because both were taken from
`C:\Users\35845\SeptaCore`; from any other root the percentage differs in its
second decimal for the reason set out above. Against everything injected per
call it is **+0.20%** (20 of 10,080).

**Decision: selective injection, gated on measurement.** The run record
(septa-54, adopted from centralbrain) must exist first, so the saving can be
shown rather than assumed. Until then the hardening that *is* in place stays
the whole story, and it works by bound rather than by algorithm: caps
enforced (CM-1..CM-4), a floor enforced (CM-7), freshness enforced (RM-6),
and a map that regenerates and compares. Those cannot drift, cannot vanish,
and cost nothing at runtime.

## 4. CI/CD, IaC, and serverless targets

If a governed project evolves into pipeline orchestration, infrastructure as
code, or serverless deployment, its gate is `terraform validate`, `tflint`,
`checkov`, `sam validate`, a plan diff — none of them Python, several of them
requiring credentials and a network.

This needs no new plane. **It is exactly SPEC-0012 (septa-49): the stage list
becomes a declaration read from the governed repository**, with per-step
`cwd`, an explicit `kind` (blocking / advisory / ratchet), and a `requires`
predicate making a step applicable only where its toolchain exists.

Two constraints that the portfolio already demonstrates are necessary:

- **A "could not measure" exit state.** A `terraform validate` that fails for
  missing credentials is not a failing gate; conflating them is how a gate
  gets disabled in its first week.
- **Governance artifacts must be checked for binding anything at all.** One
  portfolio project keeps three workflow files at `apps/game/.github/workflows/`,
  where GitHub Actions never looks — CI that reads as governance and executes
  never. That is septa-51, and it matters more in an IaC setting, where an
  unbound policy file looks exactly like an enforced one.

## Consequences

One constitutional article, three free platform controls, and three triggers
recorded. No new plane, no new language, no runtime machinery.

The through-line is the constraint the operator attached: each of these was
resolved to the smallest mechanism that makes the property real. Antifragility
became a rule about what to write rather than a system that rewrites.
Security became push protection plus a deferred extension rather than a
plane. Context became a measurement prerequisite rather than a compressor.
