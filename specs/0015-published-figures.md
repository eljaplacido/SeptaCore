# SPEC-0015: Published Figures Have Producers

- **Status:** Active
- **Date:** 2026-08-14
- **Beads:** septa-143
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

A **figure** is recomputable from the present tree by a command. It belongs in
the manifest, and the manifest is regenerated and byte-compared every run. This
specification governs figures. The other half of the distinction — the dated
reading, which is not recomputable and must never be corrected — is specified in
the section that follows this one, and is not yet declared here.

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
