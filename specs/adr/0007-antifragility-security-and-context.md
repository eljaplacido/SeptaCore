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

**93% of what the model receives before it sees the task is fixed
boilerplate.** At that ratio the lever is not compressing what is injected —
it is not injecting what is not needed. A structural task needs the repository
map; a one-line fix does not.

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
