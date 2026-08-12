# Security

## The trust boundary, stated plainly

**`septacore check` executes commands listed in a file that comes from the
repository you point it at.** That is not a bug; it is the design. The declared
gate exists so a project can say "these are my verification steps" and have the
harness run them faithfully.

The consequence follows directly:

> **Running `septacore check` on a repository you do not trust is equivalent to
> running its build scripts. Do not do it on untrusted code.**

This is the same trust model as a `Makefile`, `package.json` scripts,
`.pre-commit-config.yaml`, a `tox.ini`, or a devcontainer. SeptaCore is neither
better nor worse than those; it is the same bargain, and this file exists so
that you make it knowingly rather than discover it.

Two things reduce the blast radius, and you should use them:

- **`septacore init --dry-run`** prints the declaration it would write and
  writes nothing.
- **`septacore check --dry-run`** prints each step's *resolved* command,
  working directory and interpreter, and executes nothing. On an unfamiliar
  repository, read that output before dropping the flag.

## What the harness does and does not do

**It does:**

- read `.septacore.json` at the governed root and execute the `argv` lists it
  declares, with the governed root as the working directory;
- resolve a Python interpreter from the governed root's `.venv` or `venv`;
- walk the governed tree to count source files by language;
- read and write `.beads/issues.jsonl`, `.septacore.json`, `llms.txt`,
  `MEMORY.md` and `USER.md` under the governed root.

**It does not:**

- send anything over the network. The harness has **zero runtime
  dependencies** and makes no outbound connections. The optional Pi adapter
  invokes a locally installed agent binary, which may itself call a provider —
  that is the only path to a network, it is opt-in, and it is not part of the
  gate.
- write outside the governed root.
- capture step output. A step's stdout and stderr go straight to your terminal,
  so the harness never stores or forwards what your commands print. It also
  means **a step that prints a secret prints it to your terminal and your CI
  log** — that is your step's behaviour, not the harness's, and no different
  from running the command yourself.

## Interpreter and environment

Steps inherit the environment of the process that launched the gate. That is
convenient and it is a known sharp edge: a `VIRTUAL_ENV` pointing at the
harness's own environment is visible to your steps. Tools that check it will
warn; tools that trust it may behave oddly. Tracked as a defect, not a design
choice.

## Reporting a vulnerability

Open a **private security advisory** through GitHub's *Security → Report a
vulnerability* on this repository. That keeps the report confidential until a
fix exists.

Please include the version or commit, the platform, and a reproduction. If the
issue is a crash or a wrong verdict rather than a privilege boundary, a normal
public issue is fine and faster.

There is no bounty programme and no formal response-time commitment. This is a
small project; you will get an honest answer rather than a fast one.

## Supported versions

Pre-1.0. Only `master` is supported. There is no backporting.

## Known and disclosed

The project's own constitution ([`AGENTS.md`](AGENTS.md), Article V) forbids
committing credentials, and its record of adhering to that is imperfect and
documented rather than hidden:

- An expired AWS pre-signed URL, including a temporary `ASIA…` access key id
  and session token, was committed in `docs/history/EXTERNAL-REVIEW-2026-08-11.md`
  and remains in git history at commit `6a6b03c`. The credential expired on
  2026-08-11 and grants nothing. It is disclosed here rather than rewritten out
  of history, because rewriting history to hide an expired token is a worse
  precedent than saying so.
- [ADR-0007](specs/adr/0007-antifragility-security-and-context.md) records a
  live API key that sat untracked in the repository root during development.
  It was never committed, has been removed, and the key was rotated.

If you find a credential in this repository that is *not* listed above, please
report it privately using the process above.
