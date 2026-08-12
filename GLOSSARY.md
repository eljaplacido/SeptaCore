# Glossary

Every coined word this repository uses, in plain English. If a term sends you
looking something up, it belongs here — and if it is here and still unclear,
that is a defect in this file, not in you.

**Why this exists.** The governance documents use roughly 250 instances of
private vocabulary: `bead` 43 times, `seam` 32, `EARS` 32, `plane` 23,
`provenance` 21, `census` 16. Each was coined for a reason, and the cumulative
effect is that reading a specification means holding a dictionary in your head.
This file is the dictionary. The section at the end says which of these words
should probably be retired.

---

## If you read only one row of this file

**The gate** is the one command that decides whether the work is done. It is
`septacore check`. Everything else in this repository exists to make that
command's answer trustworthy.

---

## Work

| Term | In plain words | Why the word exists |
| :--- | :--- | :--- |
| **bead** | A work item — a task, bug or feature. Lives as one line in `.beads/issues.jsonl`. | Adopted from the `beads` tool convention. It means "ticket". |
| **ledger** | The file all beads live in. | It is append-mostly and diffable, like an accounting ledger. |
| **ready** | A bead whose dependencies are all closed, so it can actually be started now. | The queue refuses to hand out work that is blocked. |
| **claim** | Take a bead: move it from *ready* to *in progress*. | Work in flight used to be invisible — beads jumped straight from ready to closed. |
| **provenance** | What caused this to exist. Every bead must say. | Prevents a backlog of items nobody remembers the reason for. |
| **Iron Rail** | The order you must work in: failing test first, then the smallest code that passes it, then tidy up. | "Rail" because you cannot step off it — Article I forbids every shortcut around it. |
| **RED / GREEN** | The test suite is failing / passing. | Standard test-driven-development shorthand. |

## Testing and evidence

| Term | In plain words | Why the word exists |
| :--- | :--- | :--- |
| **mutant** | A deliberately broken copy of the code — one small change, like flipping `==` to `!=`. You run the tests against it to see whether anything notices. | It is the only way to find tests that run code without checking it. |
| **killed / survived** | A test failed against the broken copy (**killed** — good, the test really works) or everything still passed (**survived** — that line has no test watching it). | |
| **mutation score** | The percentage of deliberate breakages your tests catch. This repository last measured **24.5%**. | Test *coverage* says a line ran. Mutation score says a line is *checked*. |
| **the mutant is the red state** | When the fix already exists you cannot watch a test fail naturally, so you re-break the code on purpose, confirm the test fails, and restore it. | Article IX's way of keeping the Iron Rail honest for after-the-fact fixes. |
| **coverage theater** | Tests that execute code without asserting anything about it. The coverage number looks good and nothing is verified. | Named so it can be forbidden by name (Article I). |
| **denominator** | How many things a check actually looked at. Zero of them means the check proved nothing. | A stage reporting success over an empty directory is the failure GT-6 exists to stop. |

## Specifications

| Term | In plain words | Why the word exists |
| :--- | :--- | :--- |
| **EARS** | A fixed sentence shape for requirements, so each one is testable. Four kinds: *always* (Ubiquitous), *when X happens* (Event-driven), *while X is true* (State-driven), *if X goes wrong then* (Unwanted). | Prose requirements are untestable; a fixed shape forces one checkable claim per line. |
| **requirement id** (`DG-14`, `PO-13`) | An address, not an abbreviation. Two letters for which specification, then a number. | So a test can name exactly which requirement it verifies. |
| **traceability** | The rule that every requirement id must appear in the name or docstring of a test — checked by the gate. | Stops a requirement being written and then forgotten. |
| **ADR** | Architecture Decision Record: why a decision was made, with the evidence, kept even after it is overturned. | So a reversal can be understood rather than re-litigated. |
| **spec-first** | Change the specification and the decision record *before* the code, not after. | Article III. Code with no requirement behind it cannot be reviewed against anything. |

## The gate

| Term | In plain words | Why the word exists |
| :--- | :--- | :--- |
| **the gate** | The one command that decides done-or-not: `septacore check`. | If two commands can disagree, neither is an answer. |
| **oracle** | The thing that gives the verdict. There is exactly one. | Borrowed from testing literature. "The gate" says the same thing more plainly. |
| **step** (or *stage*) | One command the gate runs — a linter, a test suite, a type check. | |
| **declaration** (`.septacore.json`) | The file where a project lists its own gate steps. | Lets the harness *wrap* the gate a project already has instead of replacing it. |
| **built-in steps** | What a project gets when it has declared nothing. A guess about an unknown repository. | And because it is a guess, it is never allowed to report GREEN when it only partly fits. |
| **requires** | Paths that must exist for a step to apply. | A linter pointed at a directory that does not exist should not report failure. |
| **NOT APPLICABLE** | The step did not run because the thing it checks is not in this project. | Not a failure, and not a pass either. |
| **NOT MEASURED / could not measure** | The gate could not tell. A missing tool, a hung step, a project it was never installed into. | *"Your code is wrong"* and *"I could not check"* are different answers, and a gate with only pass/fail must lie about one of them. |
| **ratchet** | A number allowed to go down but never up — an old lint backlog, for instance. If it grows, that is a regression even though nothing failed. | Lets a project improve gradually without pretending it is already clean. |
| **census** | A count of the programming languages present, printed with the verdict, marking any language no step checks. | So a narrowed gate is visible instead of inferred from a green line. |
| **governed root** | The project being checked — as opposed to the harness doing the checking. | These were the same directory for the first two days, which hid several defects. |

## Architecture

| Term | In plain words | Why the word exists |
| :--- | :--- | :--- |
| **plane** | One layer of responsibility. There are seven in the original design; four are built. | Roughly a synonym for "subsystem". |
| **seam** | The single place where something can be swapped in or attached. Every model call goes through one function, so routing, caching or policy can be added in exactly one place. | If there are two, adding anything means adding it twice, and they drift. |
| **spine / extension** | What ships in this repository (spine) versus optional add-ons that live elsewhere (extensions). | The gate must stay green with zero extensions installed, or an extension is really a dependency. |
| **harness** | The whole thing: the rules, the gate, the ledger, the specifications. | It "harnesses" an agent — sets the envelope it works inside. |
| **NOOA** | Agents written as ordinary typed Python classes: state on the object, plain methods for anything deterministic, and methods whose body is `...` for the parts a model fills in. | An acronym from NVIDIA's pattern. The rule that matters: **a method's docstring is its prompt.** |
| **generative method** | A method with no body, marked `@generative`. The model writes the answer; the docstring is the instruction; the return type is the required shape. | Editing the code edits the prompt, so the two cannot drift apart. |
| **core memory** | `MEMORY.md` and `USER.md` — facts injected into every single model call. Size-capped, and required to exist. | Un-evictable context is the most expensive space in a prompt, so it is bounded at both ends. |
| **episodic memory** | Decision history that survives cloning the repository. Declared in the design; **does not currently work** — the folder is git-ignored. | |
| **MVH** | Minimum Viable Harness — the smallest set of rules worth having. | |
| **maturity level** (0–4) | How much harness a project gets. A throwaway script gets a formatter; a production system gets the lot. | The harness is supposed to give a *smaller* correct answer for a smaller project. |
| **plateau** | The point where work *on* the harness stops and work *with* it begins. Defined by twelve checkable properties in ADR-0009. | Without a stopping rule, a harness becomes a permanent project of its own. |
| **antifragility** | A failure makes the system permanently stronger, because the response is a new requirement and a new test — not just a patch. | Robustness returns you to where you were. This is meant to leave you better off. |
| **Cynefin** | A way of sorting problems by how knowable they are. Only one use survives here: **Disorder** means *"I cannot tell what kind of problem this is"* — and the rule is to stop and ask rather than guess. | The other uses were measured and removed (ADR-0005). |

---

## Words that have not earned their keep

Honest self-assessment, because a glossary that only defends its vocabulary is
marketing. These are the terms whose cost is higher than their value:

- **`oracle`** — "the gate" already says it, and says it better. Retire.
- **`plane`** — it means "subsystem" and carries an implied grandeur the code
  does not have. Kept only because the original design document is organised
  around it and renaming would orphan every cross-reference.
- **`spine`** — used twelve times to mean "this repository". Retire.
- **`denominator`** — precise but abstract. *"How many things did it actually
  check?"* is the same idea in words anyone can read.
- **`bead`** — genuinely ambiguous outside this repository, and the tool it
  came from is not a dependency here. `task` or `item` would cost nothing.
  Renaming it touches the ledger format, the CLI and 43 references, so it is
  recorded as a decision to make rather than one made in passing.
- **`NOOA`** — an acronym for a pattern whose one important rule can be stated
  in a sentence. Keep the rule, drop the acronym from prose.

What should **not** be simplified, because the precision is the point:
`NOT MEASURED` versus `RED`, `mutant`, `ratchet`, `provenance`, and the four
EARS patterns. Each of those distinctions was bought with a measured defect.

---

*Tracked as septa-118 (this file) and septa-119 (the plain-language pass over
specification prose and gate output). If you hit a term that is not here, that
is a bug — log it.*
