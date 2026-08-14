# SPEC-0015: Published Figures Have Producers

- **Status:** Active
- **Date:** 2026-08-14
- **Beads:** septa-143, septa-149 (FG-13/FG-14)
- **Traces to:** SPEC-0006 (RM-6 regenerate-and-compare, whose contract this
  generalises), SPEC-0012 (DG-4, the not-applicable rule this stage obeys),
  ADR-0007 (the injection-budget corrections), ADR-0009 (the per-run reading
  tables this must not destroy)

## Motivation

Four consecutive remediation rounds each corrected a published figure and each
shipped a new one. Seven documented instances, in the order they were found:

1. `README.md` published "142 EARS requirements" while the same run's gate
   printed 148.
2. ADR-0007's `~6,200` injected chars — a nine-commit-stale core-memory figure
   spliced onto a one-commit-stale map figure. **True at no commit.**
3. `climatenews` harness overhead published as 461 ms and as 199 ms inside one
   document, with nothing marking which run either came from.
4. ADR-0007's "which reports 153/153 verified", in the **present tense**.
   144/144 at `4df24cc`, 165/173 in the working tree of 2026-08-14; true at no
   commit examined.
5. ADR-0007's bolded warranty "Every figure in this table is a reading at commit
   `4df24cc`", false for three of that table's eleven rows — the output contract
   was 158 there, not 178; the payload 1,818, not 1,838; the total 10,080, not
   10,100. The same ADR prints 10,080 correctly 150 lines later.
6. `specs/0003-pi-strategy.md`'s "~10,477-character ceiling", published with no
   derivation and no command. It is arithmetically right today, which makes it
   worse rather than better: it reconstructs only through
   `len(inspect.getdoc(TriageAgent))`, and one character added to that docstring
   falsifies it with no signal anywhere.
7. `README.md`'s "each foreign project has been measured twice" against
   ADR-0009, which in the same changeset prints **three** overhead readings for
   `council`. The figure is spelled as an English word, not a digit.

**Not one of the seven is an arithmetic error.** Every one is a provenance
error: a figure published with no live link to whatever produced it. A
calculator would have caught none of them, and neither would a schema.

This repository already solved exactly this problem, once, for one artifact
class. RM-6 makes `llms.txt` regenerate-and-compare, and it has never produced a
stale-map defect because it structurally cannot. Reading `repomap.py`, that
rests on four properties, and each is load-bearing:

1. **One producer.** The published text is the return value of a single pure
   function of the tree. There is no second way to write the file.
2. **Byte comparison, not parsing.** `is_stale()` is `read_text() != render()`.
   It never parses the artifact and has no notion of tolerance.
3. **The failure message is the fix.** The stage names `--write`, so
   remediation is mechanical and nobody is tempted to hand-edit toward green.
4. **The renderer enumerates.** A new module cannot be omitted by forgetting to
   add it, because nobody adds anything.

This spec generalises properties 1–3 from `llms.txt` to a declared table of
figures. **Property 4 does not survive the generalisation** and the spec says so
in FG-4 rather than implying otherwise: a table of quantities somebody thought
to publish cannot enumerate the quantities nobody thought of.

## The distinction the seven failures turn on

Failures 2, 3, 4 and 5 are all one confusion: a **measurement of a past state or
of another repository** published in the grammar of a **live value**.

- A **figure** is recomputable from the present tree by a command. It belongs in
  the manifest, and the manifest is regenerated and byte-compared every run.
- A **reading** is not: a foreign repository, a retired catalog, a past commit,
  a timing. It belongs in the ledger, dated, and it is *never* corrected —
  ADR-0009's per-run tables are evidence, and evidence that gets edited to match
  today is destroyed evidence.

The failure mode this creates is real and named here: a mechanism that flags
every dated reading as drift creates pressure to delete the evidence. So the
ledger validates *shape* and *contradiction*, never value.

## Requirements (EARS)

- **FG-1 (Ubiquitous):** Every figure shall be produced by a deterministic
  in-process Python callable over the governed root, with no LLM, no shell
  string, and stable ordering, so that identical trees render identical text.

  In-process rather than a manifest of shell commands, deliberately.
  `SECURITY.md` already names "the gate executes commands a repository declares"
  as this project's trust boundary, and widening that surface for a
  documentation problem is the wrong trade under Article V.

- **FG-2 (Ubiquitous):** The manifest shall render to `FIGURES.md` at the
  repository root and be tracked in Git, one row per key, naming the key, the
  quantity it measures, its value, its unit, and the producer that computed it.

- **FG-3 (Unwanted):** If `FIGURES.md` does not match a fresh render, then the
  gate shall fail and name the command that regenerates it. This is RM-6, and
  the failure is the whole point of the stage.

- **FG-4 (Ubiquitous):** `FIGURES.md` shall state its own scope **in the
  negative** — warranting the rows it contains and nothing else about any other
  number in the repository — because a generated index is read as a completeness
  warranty. That is precisely how failure 5 happened: a bolded sentence
  warranted eleven rows and was true of eight.

- **FG-5 (Ubiquitous):** A measurement that cannot be recomputed from the
  present tree — a foreign repository, a past state, a retired catalog, a
  timing — shall be recorded in `specs/readings.jsonl` as a dated reading with a
  named source, and never as a figure.

- **FG-6 (Unwanted):** If two readings share a subject, a quantity, a date and a
  source but state different values, then the stage shall fail naming both.
  Failure 3 is exactly this shape and lived undetected inside the document
  written to record failure 3.

  The source is part of the identity deliberately. `council` carries **three**
  overhead readings taken on one day (421 → 166 → 211 ms) and ADR-0009 names
  which run each came from; keying on the date alone would forbid the evidence
  rather than the contradiction, which is the pressure this spec must not
  create.

- **FG-7 (Unwanted):** If a reading omits its quantity, its subject, its value,
  its unit, its date or its source, or its date is not `YYYY-MM-DD`, then the
  stage shall fail naming the line. An undated reading is a present-tense claim,
  which is failure 4.

- **FG-8 (Ubiquitous):** The number of readings recorded for each
  subject-and-quantity pair shall itself be a figure, so that prose stating how
  many times something was measured is produced rather than counted by hand.
  Failure 7 is a count spelled as an English word; a mechanism that only sees
  digits misses it.

- **FG-9 (Unwanted):** If a tracked document cites a figure key the manifest
  does not define, or a reading the ledger does not hold, then the stage shall
  fail naming the citation and the document. A cross-reference to a figure that
  has since been deleted is a live defect in this tree today
  (`specs/0014-blueprint-validation.md` cites an 87% share the README does not
  contain).

- **FG-10 (Unwanted):** If the governed root does not carry `src/septacore/`,
  `AGENTS.md` and `specs/`, then the stage shall refuse, report *could not
  measure*, and write nothing. The producers name this repository's own
  quantities; pointed anywhere else they would render a table about a repository
  that does not exist, which is RM-9's defect one module over.

- **FG-11 (Unwanted):** If a repository has no `FIGURES.md`, then the gate step
  shall be NOT APPLICABLE and shall never be RED. DG-4's rule: a small governed
  project does not acquire this ceremony by being governed.

- **FG-12 (Unwanted):** If a producer raises, then the stage shall fail naming
  the key and the exception, rather than rendering a blank cell or omitting the
  row. RM-10's rule: a quantity that cannot be measured is a fact about the
  repository, and swallowing it publishes a table with a hole in it.

- **FG-13 (Unwanted):** If a reading held by `specs/readings.jsonl` at any commit
  reachable from `HEAD` is absent at `HEAD`, or present with a different value,
  unit or source, then the stage shall fail naming the row and the commit that
  holds it. A row is only ever appended; **deleting one, or editing one, is never
  how this file changes.** Where the file's prior state cannot be read, the stage
  shall report *could not measure* and never GREEN.

  This was stated in prose from the day the ledger was written. The file's own
  header and the generated `FIGURES.md` both carry *"Append-only. A reading is
  never corrected — evidence edited to agree with today is destroyed evidence"*,
  and it was encoded in **no requirement and no test**. The series that wrote this
  requirement then violated it twice with the gate GREEN throughout: a rebase
  edited `septacore/payload-constant@2026-08-14` from `1811` to `1791` and
  rewrote its source, and deleted `septacore/beads-total` and
  `septacore/beads-closed` outright. FG-5 said a reading is never corrected; FG-5
  is a rule about where a measurement is *recorded*, and nothing anywhere was a
  rule about what may happen to it afterwards. A property held only in prose is a
  property the gate does not hold.

- **FG-14 (Unwanted):** If a tracked document cites a reading whose subject,
  quantity and date match more than one row that no later row supersedes, then
  the stage shall fail naming the citation and every row it matches.

  A citation is a promise that following it yields one value, and
  `subject/quantity@date` is not unique. FG-6 keys a reading's identity on its
  **source** as well, deliberately, so that `council`'s three overhead readings
  from one day can coexist — right for the ledger, and not sufficient for a
  citation. After the supersession recorded below,
  `septacore/payload-constant@2026-08-14` matches three rows holding two values,
  and four documents cite it. One citation resolving to two values is failure 3
  and failure 5 arriving in a new place. Multiplicity nothing cites stays legal,
  because it is evidence; multiplicity a document *points at* is a claim, and a
  claim with two values is false whichever one the reader takes.

## How a reading is withdrawn: supersession, not deletion

A recorded value can be wrong, or can turn out never to have been a reading at
all. FG-13 forbids repairing it in place, so the ledger needs a way to say *this
row is no longer the one to read* that is itself an append.

A reading may carry one optional field, and this is its whole shape:

```json
"supersedes": {"date": "YYYY-MM-DD", "why": "<free text, required>"}
```

A row carrying it supersedes **every earlier row in the file with the same
`subject`, the same `quantity`, and that `date`.** Three consequences, each
chosen rather than fallen into:

- **Earlier means earlier in the file.** That is well defined only because FG-13
  makes the file append-only, so the two requirements hold each other up: without
  FG-13 the ordering is not evidence of anything, and without supersession FG-13
  would forbid ever correcting the record.
- **The date is named rather than implied.** A supersession therefore cannot
  silently swallow a reading of the same quantity taken on a different day and
  appended later.
- **`why` is required and free text.** A withdrawal that states no reason is the
  deletion FG-13 forbids, wearing a field.

Nothing is removed. The superseded rows stay, `FIGURES.md` renders them, and
FG-8's count still counts them — how many times a thing was measured is not
changed by later deciding that one of the measurements should not be read.

The two kinds of supersession are different, and the second is why this is not
simply called *correction*:

1. **A better measurement of the same quantity.** `payload-constant` was recorded
   from an unpinned working tree; the superseding row carries the value rendered
   in a detached worktree at a named commit, by the command that renders it. The
   superseded row is not wrong about the tree it was taken from — it is
   unreproducible, which is a different defect and is why the new row exists.
2. **Withdrawal, because the quantity was never a reading.** FG-5 makes a
   recomputable quantity a **figure**. `septacore/beads-total` and
   `septacore/beads-closed` are recomputed from a ledger in this tree by
   `python -m septacore.beads list`, so they were misfiled the day they were
   written. The right response is not to delete them — that is how the file lost
   them once already — but to append a row recording that they are withdrawn as
   readings, and why. Their value is the string `withdrawn`, because FG-7 forbids
   an empty one and restating the number would republish the misfiling.

## FG-13's comparison base, and how it can be defeated

The check needs a prior state to compare `HEAD` against. There were two
candidates and they fail differently.

**Chosen: Git history.** `git log HEAD -- specs/readings.jsonl` for the commits
that touched the file, `git show <sha>:specs/readings.jsonl` for what each held,
and every row found there must still be present at `HEAD`.

**Rejected: an in-file hash chain.** It is self-contained, needs no repository,
and never degrades to could-not-measure — real advantages, since the chosen
mechanism does both. It was rejected because it is defeated by precisely the
operation that caused this defect. The rebase that edited a row rewrote the whole
file, and any tool able to do that recomputes a chain over the edited rows in the
same pass. A seal stored beside the thing it seals, and regenerated by the same
command that edits it, is a checksum of the editor's own work.

**Declared defeat modes.** Every honesty mechanism in this repository that left a
weakness implied has had that weakness found by an adversary within one round, so
they are stated rather than left to be discovered:

1. **A history rewrite defeats it completely, and that is how the violation it
   exists for was committed.** The check reads only the history `HEAD` can reach.
   `git rebase`, `git commit --amend` and `git filter-branch` rewrite that
   history, so a row deleted *during* a rewrite is a row no reachable commit ever
   held. The three rows FG-13 now protects were recovered by hand from
   `wip/all-streams-2026-08-14`, a branch the check cannot see, and **FG-13 would
   not have caught the deletion it was written for.** It catches an edit committed
   *on top of* an honest history; it does not catch an edit committed *by
   rewriting* one. What a rewrite still leaves behind is outside the file — a
   reflog, a diverged remote, a changed sha — which is the whole reason Git
   history beat the chain rather than a claim that it is safe.
2. **A shallow clone measures nothing, and says so.** With only `HEAD` fetched
   the check compares the file to itself. It therefore reports *could not
   measure* when `git rev-parse --is-shallow-repository` is true, rather than the
   GREEN a zero denominator would otherwise buy. `.github/workflows/check.yml`
   sets `fetch-depth: 0` for this requirement alone; a CI configuration that
   forgets it turns the stage amber, never green.
3. **No repository, no `git`, no history for the file** — *could not measure*,
   never RED. GT-6 and FG-10's rule: a stage that cannot see the evidence has not
   found the evidence sound.
4. **A row's first commit is unprotected**, having no earlier state to differ
   from. FG-13 protects evidence from later revision, never from its author. A
   reading that is wrong when written stays wrong until something supersedes it.
5. **It is blind to order and to everything that is not a row.** It asks only
   whether every row ever committed is still present. Reordering the file, or
   rewriting its comments and its header — including the sentence that states the
   append-only rule — passes.

## Non-goals

- **Extracting numbers from prose and checking them.** Rejected on evidence.
  `461` is `climatenews`'s harness overhead in ADR-0009 and the pre-pruning
  census cost on 28 files in ADR-0008; `4000` is the map cap, the `MEMORY.md`
  cap and a component of the injection ceiling. A heuristic keyed on digits
  binds unrelated quantities together and is wrong about one of them. It also
  cannot tell a dated reading from a live claim, which is the class that
  produced four of the seven failures.
- **Marking every occurrence of a figure inline.** It would force N restatements
  of one quantity to agree, which this design instead achieves by removing the
  restatements. An unmarked figure is invisible to the gate either way — but
  markers advertise coverage the mechanism does not have, and FG-4 exists
  because that advertisement is itself a failure mode here.
- **Re-rendering a producer at a named past commit.** This is the only mechanism
  that catches failures 2 and 5, and it is deferred, not dismissed: it needs a
  detached `git worktree`, degrades to could-not-measure on a shallow clone, and
  an advisory that is permanently could-not-measure is indistinguishable from an
  absent stage (GT-6). Tracked separately.

## Provenance

Found by a survey of every numeric claim in `README.md`, `ARCHITECTURE.md`,
`specs/*.md` and `specs/adr/*.md` on 2026-08-14 — 712 number-bearing lines after
filtering requirement ids, dates, section numbers and commit shas. Each figure's
command was run and the result compared. Fifty-seven figures were confirmed
regenerable-and-correct; three of the seven historical failures were found still
live in the tree, and six further defects of the same class were found that no
previous round had recorded. The three live ones and the six new ones are listed
in the migration section of the pull request that introduced this spec.

**FG-13 and FG-14 were added on 2026-08-14, one round later, and their provenance
is this spec's own mechanism failing** (`septa-149`). The rebase that split a
working tree into the thirteen-commit stack this requirement lands on edited
`septacore/payload-constant@2026-08-14` from `1811` to `1791` and deleted
`septacore/beads-total` and `septacore/beads-closed`. The gate was GREEN before
that change and GREEN after it, because nothing compared the ledger to its own
past: FG-6 saw no contradiction (the edit replaced a row rather than adding one),
FG-7 saw six well-formed fields, FG-9 saw no dangling citation, and FG-3 compares
`FIGURES.md` to a fresh render of the *edited* ledger, which matched. Five
requirements passed over a destroyed row. That is the same shape as every failure
in the list above — a property everybody believed was held, held by nothing — and
it is recorded here rather than in a commit message because **this is the ninth
consecutive round in which this repository has shipped a false published claim.**
Nine rounds is not evidence that the authors need to be more careful. It is
evidence that care is not the mechanism, which is the whole premise of Article IX
and the reason a correction that adds no requirement is not a correction.

The false universal that made this round necessary belongs here too, because it
is the emblem of the class. ADR-0007's correction of failure 5 closed with
*"1,811 is true of no tree at all"* — a universal quantifier, written inside the
sentence whose purpose was to end false claims, and false: `K` is exactly `1811`
at `b76881c` and `d804243`, two commits of the very stack that shipped the
sentence (`septa-150`). A claim over *every tree* cannot be checked by any
mechanism in this spec, and the rule that follows from it is narrower than a
requirement and belongs in prose: **do not quantify over what you did not
enumerate.** State the trees you measured, the commits you measured them at, and
the command.
