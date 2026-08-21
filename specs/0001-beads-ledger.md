# SPEC-0001: Deterministic Beads Ledger

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-2 (this spec), septa-4 (implementation), septa-81, septa-127,
  septa-147 (BL-11)
- **Traces to:** ADR-0001 (local Git-bound issue tracking, no external APIs)

## Motivation

Agents must query, create, and update work items programmatically against
`.beads/issues.jsonl` (AGENTS.md, Article IV). The current scaffold can only
read the file, ignores dependencies when computing ready work, and offers no
provenance-tagged write path for discovered work.

## Data model

One JSON object per line. Fields: `id`, `type` (bug|epic|feature|task|chore),
`priority` (0-4), `status` (ready|in_progress|blocked|closed), `title`,
`deps` (list of bead ids), `provenance` (parent task or "bootstrap"),
`created` (ISO date).

## Requirements (EARS)

- **BL-1 (Ubiquitous):** The ledger shall persist work items as one JSON
  object per line in `.beads/issues.jsonl`.
- **BL-2 (Ubiquitous):** The ledger shall expose ready work ordered by
  priority tier ascending (0 = critical first).
- **BL-3 (State-driven):** While a bead has any dependency whose status is
  not `closed`, the ledger shall exclude that bead from ready work.
- **BL-4 (Event-driven):** When an agent logs discovered work, the ledger
  shall append a bead with an auto-assigned sequential id and a mandatory
  provenance tag linking the parent task.
- **BL-5 (Event-driven):** When a bead's status changes, the ledger shall
  persist the transition while preserving all other records.
- **BL-6 (Unwanted):** If a status transition targets an unknown bead or an
  invalid status value, then the ledger shall raise an error and leave the
  file unmodified.
- **BL-7 (Unwanted):** If a created bead references an unknown dependency,
  then the ledger shall raise an error and leave the file unmodified.
- **BL-10 (Unwanted):** If two writes to the ledger overlap, then neither
  shall be lost and the file shall never be left partially written.

  Measured, and it is reachable in exactly the workflow this harness is built
  for. Six concurrent `septacore create` calls against one ledger produced
  **four beads, two of them printing `created septa-4`**, with one write
  silently overwritten — every caller exited 0 and reported success:

  ```
  created septa-4: conc2     <- lost
  created septa-4: conc1
  created septa-6: conc4
  created septa-5: conc3
  ```

  `create` is a read-modify-write and Article IV makes it the *only* sanctioned
  path, so an agent fleet logging discovered work loses some of it and nothing
  says so. A ledger that drops entries under concurrency is worse than one that
  refuses, because the loss is invisible.

  Two mechanisms, both stdlib and cross-platform: an exclusive-create lock file
  serialises the read-modify-write, and the write itself goes to a temporary
  file replaced atomically, so a process killed mid-write leaves the previous
  ledger intact rather than a truncated one.

- **BL-11 (Unwanted):** If the operating system refuses the lock acquisition
  because the lock is already held, then the ledger shall keep waiting until
  its timeout expires — whatever error the platform raises to signal that
  refusal — and shall never abandon the write. If the refusal outlives the
  timeout, then the ledger shall report `LedgerBusy` with the refusal attached,
  never a bare permission error.

  Provenance: bead septa-147, found by the harness running against itself. The
  BL-10 test `test_bl10_concurrent_creates_do_not_lose_beads` fails
  intermittently on Windows. It is not flaky; it is BL-10 still being false on
  one platform, because the acquire loop was written against one operating
  system's contention signal.

  POSIX refuses a held `O_CREAT | O_EXCL` open with `EEXIST` (`FileExistsError`).
  Windows refuses it with `EACCES` (`PermissionError`) whenever the lock file
  sits in the *delete-pending* window — the interval after the previous holder
  unlinks it and before the directory entry disappears. The loop caught only
  `FileExistsError`, so the second signal escaped the retry and aborted the
  write. Measured over 300 trials of eight concurrent `create` calls on one
  ledger, on the commit that declared BL-10 satisfied:

  ```
  trials=300  trials_with_a_bead_missing=8      (2.7%)
  every failure: PermissionError [Errno 13] at os.open(lock, O_CREAT|O_EXCL)
  ```

  Eight beads were asked for, seven were written, and the loser was a caller
  that only had to wait ten milliseconds. Both CI legs run `ubuntu-latest`
  (Article VII), so the gate could never have seen this: BL-10 was verified by
  a test that can only exercise the POSIX half of its own requirement.

  BL-10's wording is correct and stands unchanged — "neither shall be lost" is
  exactly the property that was violated. BL-11 exists because the wording was
  never the defect: it states the platform-neutral obligation that BL-10's
  implementation quietly assumed, so that a test can bind to it.

- **BL-9 (Unwanted):** If the ledger file does not exist, then every command
  shall report that it could not measure and name the path, never raise
  `FileNotFoundError`. A repository that has not adopted the ledger is a
  normal state, and `septacore init --with-ledger` is the remedy.

- **BL-8 (Ubiquitous):** `TriageAgent` shall source ready work exclusively
  through the ledger, inheriting dependency-aware readiness (supersedes the
  scaffold's status-only filter).

- **BL-12 (Ubiquitous):** An id shall be unique across **every ref in the
  repository**, not merely within the working tree. `create` shall allocate
  above the highest id found in the ledger at any local branch, tag or
  remote-tracking ref, so that two branches cut from one commit cannot mint the
  same id.

  **Provenance.** Five occurrences on 2026-08-19 and 2026-08-20 (septa-155,
  raised to p0 on the fifth). `_next_id` took `max()` over the working tree
  alone. A branch off `master` minted a colliding `septa-129`; the delivery
  branch minted `septa-153`, already claimed by a pushed pull request; the
  traceability branch inherited that collision through the recovery; and a
  branch off the merged `master` minted `septa-154` against the delivery
  branch's. Every recovery worked by copying one branch's ledger onto another,
  which is why **every pull request in that session had to be stacked** — the
  allocator, not the work, is what made parallel development impossible.

  **The limit, stated rather than discovered.** A branch that exists only on a
  remote this clone has never fetched is invisible to any local scan and can
  still collide. That is narrower than the failure this requirement removes,
  and it is what BL-13 exists to catch.

- **BL-13 (Unwanted):** If the ledger contains two beads with the same id, then
  every ledger operation shall raise rather than pick one. A duplicate is
  unrecoverable in band — septa-133 records that there is no amend path and no
  reopen — so the only safe behaviour is to refuse to read it, at the first
  command that touches it rather than at the merge that buries it.

- **BL-14 (Ubiquitous):** A bead id shall be prefixed with the identity of the
  project it belongs to, resolved in this order and no other:

  1. a `prefix` declared under `ledger` in `.septacore.json`;
  2. otherwise the prefix the ledger's own beads already use, so that renaming
     a directory cannot fork the identity of work already recorded;
  3. otherwise a prefix derived from the repository identity — the basename of
     the git remote, else the directory name — lowercased, with anything
     outside `[a-z0-9]` collapsed to a hyphen.

  **Provenance.** septa-121, and operator direction on 2026-08-21. Every
  governed project's work items were called `septa-N`. A repository adopting
  this harness had its own backlog named after somebody else's, and the id
  carried no information about what it belonged to.

  **Order two is the load-bearing one.** Deriving on every call would mean a
  directory rename silently starts a second numbering scheme inside one ledger,
  and ids are immutable, so both would be permanent. The ledger's own history is
  the only stable answer once any bead exists.

- **BL-15 (Unwanted):** If a ledger contains beads under more than one prefix,
  then every ledger operation shall raise. Two prefixes mean two numbering
  schemes sharing a file, so `septa-7` and `other-7` are different work with
  interchangeable-looking names, and BL-12's uniqueness argument does not hold
  across them.

  **Deliberate non-goal: the id does not encode a stage, phase or maturity
  level.** It was proposed and is rejected on the project's own evidence. An id
  is immutable — septa-133 records that there is no amend path and septa-134
  that there is no reopen — while a stage moves by design, since ADR-0002 makes
  promotion evidence-gated in both directions. An id reading `l1-14` on a
  project that reached Level 2 is a value baked into an immutable string that
  describes a property which has since changed, which is exactly the stale-figure
  class SPEC-0015 exists to prevent, in the one place the mechanism cannot reach.
  Anything a reader wants to know about a bead's stage belongs in a mutable
  field the ledger can update, beside `status` and `priority`.
