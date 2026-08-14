# ADR-0004: Per-Plane Language Contract

- **Status:** Accepted
- **Date:** 2026-08-11
- **Beads:** septa-24
- **Relates to:** ADR-0001 (Level 0/1 adoption), ADR-0002 (plane activation
  map), ADR-0003 (which stated the stack in prose; this ADR supersedes that
  section with a binding per-plane contract)

## Context

An external architectural review proposed a five-language stack — Python,
TypeScript, Rust, Markdown/YAML, TLA+ — and characterised the repository's
Python weight as a defect. The concern deserves a real answer rather than an
appeal to ADR-0003, because "we are Python-only" is a poor argument if the
seams for other languages are missing.

Two things had to be established first: what the blueprint actually
prescribes, and whether each future language has somewhere to plug in.

## What the blueprint prescribes, verified

The review's language table was presented in a single authoritative voice.
Checked against `Agentic Development Harness Blueprint.md`:

| Prescription | Blueprint support |
| :--- | :--- |
| Rust for Headroom's `ContentRouter` native modules | **Yes** — line 87 |
| TLA+ / PlusCal for multi-agent protocol verification | **Yes** — lines 84-85, 127 |
| OPA for Level 3 policy enforcement | **Yes** — lines 16, 19, 83 |
| TypeScript as the integration/orchestration layer | **Zero occurrences** |
| Pydantic for the NOOA typed classes | **Zero occurrences** |

Two of the five layers are the reviewer's extrapolation delivered in the
same register as the three that are sourced. This is the identical failure
mode ADR-0003 was written to catch — specified and built conflated — one
level up, at the level of what the specification itself says. Recording it
here so the distinction survives the conversation that produced it.

Note also that the review's own conclusion, read literally, prescribes the
current repository: agent logic in Python (built), TypeScript for *"MCP
tools and Pi shell extensions"* (we author none), Rust *"if you need to
build the custom context-compression proxy"* (conditional, and we have no
proxy), everything else Markdown and YAML (48% of tracked bytes).

## The measurement that reframes "Python-heavy"

Tracked bytes at commit `5d20e90`: **Markdown 48.2%, Python 47.7%**, the
remainder JSONL, TOML, YAML and text. Excluding the blueprint itself as an
input document, authored content is ~63 KB Markdown against ~90 KB Python.

GitHub reports the repository as 100% Python because Linguist classifies
Markdown as `prose` and YAML/JSONL as `data`, excluding both from the
language bar. In a harness where the docstring *is* the prompt and
`AGENTS.md` *is* the control plane, that display cannot represent roughly
40% of the load-bearing content. The language bar is not a measurement of
this architecture.

## Decision

Each plane binds to a language, a seam, and an activation trigger. A
language may not enter the repository until its plane activates *and* its
trigger fires.

| Plane / component | Language | Status | Seam it plugs into | Activation trigger |
| :--- | :--- | :--- | :--- | :--- |
| 1 — constitution, specs, ADRs, skills | Markdown + YAML frontmatter | **Active** | files read by every harness | — |
| 2 — NOOA agents, deterministic tools | Python (stdlib dataclasses) | **Active** | — | — |
| 3 — core memory (L1) | Markdown | **Active** | `CoreMemory` | — |
| 3 — episodic ledger (L2) | Python + DuckDB | Deferred | new module | measured context rot |
| 4 — Cynefin routing | Python | Deferred | strategy selection at `LLMStrategy` | >1 agent class with materially different cost/capability |
| 5 — Headroom compression | **Rust** core + Python binding | Deferred | decorator over `LLMStrategy.complete` | measured token pressure |
| 5 — Guardian policy gateway | **Rego** on OPA + Python call site | Deferred | **none — must be built first** | shared ownership, or an agent gaining write credentials |
| 6 — evaluation gate | Python | **Active** | `scripts/check.py` | — |
| 7 — SRR evaluation chamber | Python | Deferred | — | Level 4 |
| CI | YAML | **Active** | — | — |
| MCP server exposing harness tools | **Python, not TypeScript** | Deferred | wraps `BeadsLedger`, `RepoMap`, `Traceability` | a second harness needs programmatic access |
| Pi shell extension | **TypeScript** | Deferred | Pi's extension API | a capability that must live inside Pi |
| Protocol verification | TLA+ / PlusCal | Deferred | — | concurrent multi-agent handoff |

Three entries deserve their reasoning stated, because they diverge from the
review.

**An MCP server here belongs in Python.** The review assigns MCP to
TypeScript on the grounds that the ecosystem is TS-biased. That is true of
the ecosystem and false for this repository: such a server would expose the
beads ledger, the repository map and the traceability gate, all of which are
Python objects with tested behaviour. A TypeScript implementation would
either reimplement that domain logic or shell out to Python, and the first
duplicates the single source of truth Article III requires. Ecosystem
gravity is not a reason to fork a domain model.

**TypeScript's genuine entry point is narrower than claimed.** Pi is a
TypeScript program, so anything that must execute *inside* Pi is TypeScript
by necessity. Nothing today must. We drive Pi across a process boundary
whose contract is pinned by SPEC-0003's thirteen requirements and exercised
offline through the injected `Runner` seam.

**Rego has no seam, and that is the one real architectural gap.** Rust and
TypeScript both have somewhere to attach when their triggers fire. There is
no policy evaluation point anywhere in the codebase — no call site that asks
"is this action permitted" before performing it. Building the Guardian
gateway therefore costs more than adding a language: it requires
retrofitting a decision point into existing call paths. This is recorded as
the highest-value architectural investment available ahead of trigger, and
deliberately *not* taken now, per ADR-0002's evidence gate.

## The blocking conflict: `--no-tools` versus `headroom_retrieve`

Discovered while auditing the Rust seam, and load-bearing enough that it
would have halted the work mid-flight.

Blueprint line 98 specifies the Compress-Cache-Retrieve protocol: the
transport layer injects a retrieval tool schema (`headroom_retrieve`) that
*"the foundational model autonomously invokes"* when compressed context
proves insufficient.

SPEC-0003 PS-2 passes `--no-tools` to Pi on every invocation, precisely so
that Article II rule 5 — *generative methods produce values, never effects*
— is physically impossible to violate rather than merely promised.

**These are mutually exclusive.** Headroom cannot be added behind the
existing seam without first resolving it.

Resolution, decided now so it is not litigated under delivery pressure:

1. **Article II rule 5 governs *effects*, not *reads*.** A retrieval of
   content the harness itself compressed moments earlier, from a local
   hash-indexed cache the harness owns, changes no state outside the
   inference transaction. It is deferred prompt assembly, not an effect.
   The rule is clarified to that effect; it is not weakened.
2. **The enforcement mechanism must change with it.** `--no-tools` is
   binary. Permitting retrieval means permitting Pi's tool mechanism, so the
   guarantee must be re-established by an allowlist of exactly one tool,
   with three invariants, each of which shall be pinned by a test before any
   compression code is written:
   - the tool schema is generated by the harness, never accepted from the
     model or the provider;
   - the handler is local, and can only return bytes previously placed in
     the cache by this same call;
   - no second tool can be invoked, asserted the way PS-12's
     no-newline-in-argv invariant is asserted today.
3. **Until all three hold, CCR degrades rather than relaxes.** Compression
   ships with the Context Tracker's proactive pre-expansion (blueprint line
   99) and no model-invoked retrieval. Losing autonomous retrieval is an
   acceptable cost; losing the Article II guarantee is not.

## Pydantic: a real open question, not a deferral

`strategies.py::_coerce` hand-rolls structural coercion of decoded JSON into
declared return annotations — nested dataclasses, list and tuple element
types, unknown-key filtering. That is a reimplementation of what Pydantic
does, kept because ADR-0001 buys a zero-runtime-dependency harness and the
current contracts are shallow.

This is the one place in the repository where a library would plausibly beat
our code today, so it gets a sharper trigger than the other rows: adopt
Pydantic when a return contract becomes nested beyond one level, or when
validation errors need to be fed back to the model as a repair prompt.
Neither has happened. `_coerce` is
[figure: strategies.coerce_lines](../../FIGURES.md) lines and fully tested.

*This sentence read "`_coerce` is 25 lines" — undated, present tense — and it
stayed 25 for exactly as long as the decoder validated nothing. PS-15 and PS-16
moved it, and the key moved with it, which is the only reason the trigger above
still means what it says: the whole argument for keeping this code rather than
adopting Pydantic is that it is small, so its size is load-bearing and a
restated number would have gone stale inside the change that falsified it.*

## Consequences

Adding a language is now a contract change requiring a superseding ADR,
rather than a preference. Each future language has a named seam, so none
requires rework of agent code when its trigger fires — except Rego, whose
missing seam is stated rather than discovered later.

There is also a cost specific to this class of system, which justifies the
conservatism independently of ADR-0001. `llms.txt`
([figure: repomap.cap](../../FIGURES.md) chars) and `MEMORY.md`
([figure: memory.cap.memory_md](../../FIGURES.md) chars) are injected into every generative call and
hard-capped by the gate. Every language added spends that budget on modules,
build files and toolchain conventions the agent must carry. A harness whose
central thesis is bounded context pays for polyglot twice: once in
toolchain, once in the context budget it exists to protect. Article VII
additionally requires the CI gate to be identical to the local one, so a
cargo or npm toolchain moves the gate from seconds to minutes for every
change, including changes that touch none of it.
