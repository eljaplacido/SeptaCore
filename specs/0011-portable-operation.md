# SPEC-0011: Portable Operation

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-46, septa-36, septa-80, septa-92
- **Traces to:** ADR-0006 (single-repository spine), AGENTS.md Article I (the
  gate is the only oracle), SPEC-0010 (the gate's own contract)

## Motivation

Every tool in this repository assumes it lives inside the repository it
governs. Two call sites make that concrete:

```
beads.py:157       Path(__file__).resolve().parent.parent.parent / ".beads" / "issues.jsonl"
scripts/check.py:16  REPO_ROOT = Path(__file__).resolve().parent.parent
```

Installed with `pip install septacore`, the first resolves the ledger to
`<venv>/Lib/.beads/issues.jsonl`. The second is worse: pointed at another
project, the gate runs every stage with `cwd=REPO_ROOT`, so it lints and
tests **SeptaCore** and reports GREEN about a repository it never read.

This is not a configuration gap. **The gate has no concept of a governed
repository distinct from itself**, and every claim of the form "humans, CI
and agents all see the same gate" is true only in the degenerate case where
governed and governor are the same tree.

It went unnoticed because it is unobservable from the inside. A portfolio
audit across five real projects found it in all five, along with its
companion defect — three stages that reported GREEN over an absence, fixed
separately as SPEC-0010 GT-6.

Portability is also now a prerequisite rather than a distribution concern:
the harness is to be driven from the Pi CLI against real projects as its
acid test (septa-56), which cannot happen while the tools can only govern
their own checkout.

## Requirements (EARS)

- **PO-1 (Ubiquitous):** The governed repository root shall be resolved in
  strict precedence — an explicit argument, then the `SEPTACORE_REPO`
  environment variable, then the **nearest ancestor of the working directory
  carrying a governed marker**, then the Git top level *only if it too
  carries one*, then the working directory itself. It shall never be derived
  from the location of the installed module.
- **PO-6 (Unwanted):** If the Git top level carries no governed marker, then
  it shall not be selected as the root.

  This requirement exists because the obvious design is unsafe and was
  caught by its own test rather than in review. The first draft of PO-1 fell
  back to the Git top level unconditionally. On the operator's machine
  `C:\Users` is itself a Git working tree, so resolution from any directory
  beneath it returned `C:\Users` — the harness would have taken the entire
  home directory as the repository it governs, and run a gate over it.

  An enclosing unrelated repository is not a rare accident; dotfile
  management, a stray `git init`, or a home-directory backup all produce it.
- **PO-11 (Unwanted):** If the working directory lies inside a Git working
  tree, then the search for a governed ancestor shall not ascend above that
  tree's root.

  PO-6 alone was insufficient, and the first implementation defeated it.
  The walk-up for a governed marker returned *before* PO-6's guard was
  reached, so a directory merely *named* `specs/` in an unrelated ancestor
  captured the resolution. Reproduced: with the Git top level at
  `.../innerproject`, the harness governed `.../outer` — a different,
  enclosing, non-Git directory — because `outer/specs/` existed.

  The source carried a comment asserting this fallback "cannot escape into
  an unrelated tree". **That claim was false when written.** A repository
  boundary is a boundary: the search may look upward for the project's own
  root, never past it into somebody else's.
- **PO-12 (Ubiquitous):** Every subcommand that inspects the repository shall
  receive the resolved root. A subcommand that reads the process working
  directory instead reports on a tree other than the one it just named.

  Measured: `septacore memory --repo X` printed `X` and then reported
  `GREEN - manifests within caps` about manifests of 9,000 and 5,000
  characters against caps of 4,000 and 2,000 — because it had validated
  SeptaCore's own manifests. The header and the verdict described different
  repositories, which is worse than either failing or refusing.
- **PO-2 (Ubiquitous):** Every gate entry point shall accept an explicit
  root, so a caller can govern a repository without changing directory.
- **PO-3 (Ubiquitous):** The beads ledger shall be located under the
  resolved root, so an installed harness reads the project's ledger rather
  than one beside its own source.
- **PO-4 (Ubiquitous):** The gate shall run each stage with the resolved root
  as the working directory, and shall print that root before the first
  stage, so a run against the wrong tree is visible in its first line rather
  than inferred from its results.
- **PO-5 (Unwanted):** If a resolved root contains none of the artifacts the
  harness governs, then the gate shall say so and fail rather than report a
  vacuous pass. This is GT-6 applied at the root level: a repository the
  harness has never been installed into is *not measured*, not green.

### Installed-ness is proof, never a shared filename

- **PO-13 (Unwanted):** If the resolved root carries no artifact SeptaCore
  itself creates — `.septacore.json` or `.beads/` — then the harness shall
  report NOT MEASURED and name the remedy, **even when generic governance
  files are present**. `AGENTS.md`, `specs/` and `scripts/check.py` are
  evidence that somebody governs this repository; they are not evidence that
  *this harness* does.

  PO-5 made refusal depend on *all* markers being absent, and two of the four
  are names the industry now shares. Measured against two of the operator's
  real projects, neither of which had ever heard of SeptaCore:

  ```
  archetypeagents/council   markers present: ['AGENTS.md']  -> require_governed PASSES
  climatenews               markers present: ['AGENTS.md']  -> require_governed PASSES
  ```

  Both carry `AGENTS.md` for Claude Code, Cursor and OpenCode — it is an
  emerging cross-vendor convention, and that is exactly why it cannot serve as
  proof of installation. The harness then ran its built-in stages against both,
  which is how the DG-14 false GREEN and the DG-10 interpreter defect were
  reachable at all.

  The distinction that resolves it, and it is the same one DG-14 draws one
  level up: a shared filename is a *coincidence*; an artifact the harness
  writes is a *decision*. Resolution may still use the generic markers to find
  where a project's root is — that is a different question from whether the
  harness was ever installed into it.

- **PO-14 (Unwanted):** If a path matches a governed marker only because the
  filesystem is case-insensitive, then it shall not count. A marker shall match
  the name on disk exactly.

  `Path.exists()` answers the filesystem's question, not the harness's. On
  NTFS — and on a default macOS volume — a directory containing `agents.md`,
  `Specs/` or `.Beads/` satisfies every marker test, so a repository can be
  claimed as governed by a file whose name merely resembles one. The same
  mechanism would let `.SEPTACORE.JSON` prove installation under PO-13.

  This is the filesystem's answer to a different question than the one asked.

### The operator-facing surface

- **PO-7 (Ubiquitous):** A single console entry point, `septacore`, shall
  expose the harness's commands, so daily operation requires neither
  `python -m` nor knowledge of module paths.
- **PO-8 (Ubiquitous):** Every subcommand shall accept `--repo`, and shall
  act on the resolved root rather than on its own checkout.
- **PO-9 (Ubiquitous):** The ledger shall support claiming work — a
  transition to `in_progress` — because BL-6 defines the status, BL-5
  requires transitions to persist, and no sanctioned command reached it
  while Article IV forbids hand-editing the file. Work in flight was
  therefore invisible: a bead went from `ready` to `closed` in one step, and
  a p0 defect went from nonexistent to closed in a single commit.
- **PO-10 (Ubiquitous):** The entry point shall report the governed root
  before acting, so an operator can see which repository a command touched
  rather than infer it.

## Deliberate non-goals

Making the *stage list* configurable per repository is SPEC-0012 (septa-49),
not this one. That change is larger and carries a real risk — a declaration
the governed repository controls is a place the gate can be quietly narrowed,
which is the hole GT-3 was written to close one level up. This specification
only moves the *root* out of `__file__`; the stages stay pinned in code and
stay honest.
