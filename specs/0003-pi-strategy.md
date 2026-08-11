# SPEC-0003: Pi LLMStrategy Adapter

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-6
- **Traces to:** ADR-0001 (Pi as the execution shell), AGENTS.md Article II
  (generative methods produce values, never side effects)

## Motivation

`@generative` methods currently compile a `GenerativeCall` and hand it to an
`LLMStrategy` that does not yet exist in production form. This spec defines
the first real adapter: a bridge from `GenerativeCall` to the locally
installed Pi terminal agent (`@mariozechner/pi-coding-agent`).

## Empirical findings that constrain the design

Both observed directly against Pi 0.65.2 on this machine:

1. **Inline prompts are corrupted by the shell.** A prompt containing JSON
   braces and quotes passed as an argv message was split into two separate
   user messages by PowerShell. Payloads must travel as `@file` references.
2. **Pi exits 0 on hard API failures.** A credit-exhaustion 400 surfaced only
   as `stopReason: "error"` plus `errorMessage` inside the JSONL event
   stream, with process exit code 0. Exit code alone is not a health signal.
3. **Any newline inside an argv value makes Pi exit silently.** A
   `--system-prompt` value containing `\n` produced a 150-byte stream (a
   session event and nothing else), exit code 0, empty stderr. The identical
   invocation with the newlines replaced by spaces, or with a *file path*
   passed to `--system-prompt`, ran normally. Since a NOOA system prompt is
   a class docstring anchored by a core memory block, it is always
   multi-line, so it must travel as a file.

## Invocation contract

    pi --print --mode json --no-tools --no-session --no-skills \
       --system-prompt <system-prompt-file> @<payload-file>

`--no-tools` is constitutionally required: it makes side effects physically
impossible during generation (Article II rule 5). `--no-session` keeps hot
memory ephemeral. `--no-skills` prevents ambient skill discovery from
mutating a prompt that must derive solely from docstrings.

## Requirements (EARS)

- **PS-1 (Ubiquitous):** `PiStrategy` shall satisfy the `LLMStrategy`
  protocol, translating one `GenerativeCall` into one Pi invocation.
- **PS-2 (Ubiquitous):** The invocation shall always include `--print`,
  `--mode json`, `--no-tools`, `--no-session`, and `--no-skills`.
- **PS-3 (Ubiquitous):** The system prompt shall be the call's
  `system_prompt`, followed by the rendered core memory block when non-empty,
  written to a file under `history/` and passed to `--system-prompt` as a
  path.
- **PS-12 (Ubiquitous):** No element of the constructed argv shall contain a
  newline character, because Pi exits silently when one does.
- **PS-13 (Ubiquitous):** The rendered repository map (SPEC-0006, RM-8)
  shall be appended to the system prompt when present, so the model plans
  against real module paths. It is anchoring context of the same kind as
  core memory and belongs in the same block.
- **PS-14 (Ubiquitous):** The subprocess runner shall detach the child's
  standard input (`stdin=DEVNULL`). Pi blocks indefinitely on an open stdin,
  so a generative call inherits a hang from whatever launched it. A
  generative call is non-interactive by construction — the payload travels
  as a file (PS-4) and there is nothing for the child to read.
- **PS-4 (Ubiquitous):** The task payload (instruction, arguments, state,
  and output contract) shall be written to a file under `history/` and
  referenced as an `@file` argument, never passed inline as an argv message.
- **PS-5 (Event-driven):** When Pi emits its JSONL event stream, the strategy
  shall extract the text of the final assistant message.
- **PS-6 (Unwanted):** If any assistant message carries an `errorMessage` or
  `stopReason` of `error`, then the strategy shall raise `PiInvocationError`
  containing that message, regardless of process exit code.
- **PS-7 (Unwanted):** If the process exits non-zero, then the strategy shall
  raise `PiInvocationError` including the captured stderr.
- **PS-8 (Ubiquitous):** The strategy shall decode the assistant text into
  the call's `return_type`, tolerating markdown code fences.
- **PS-9 (Unwanted):** If the payload cannot be decoded into `return_type`,
  then the strategy shall raise `PiDecodeError` naming the expected type.
- **PS-10 (Ubiquitous):** The subprocess invocation shall be injected as a
  runner seam, so the check gate exercises the strategy with zero network
  access and zero token spend.
- **PS-11 (Unwanted):** If the Pi executable cannot be resolved on PATH,
  then the strategy shall raise `PiInvocationError` naming the executable,
  never a bare `FileNotFoundError`.

### PS-14 provenance

Found the same way as PS-11: by running the harness for real, not by unit
tests. The live default-provider run was killed after nine minutes with zero
bytes on both stdout and stderr; the identical invocation with stdin closed
completed in sixty-two seconds. Provider, model, key and endpoint were all
healthy throughout — a direct HTTP call to the same endpoint answered in
twelve seconds.

The failure mode is worth naming precisely, because it is invisible in the
place the harness is usually exercised. Run from an interactive shell, stdin
reaches EOF and the call succeeds; run from CI, cron, a background job, or
another agent harness, stdin stays open and the call hangs forever with no
diagnostic. That is exactly the unattended operation SPEC-0005 exists to
support, and the injected runner seam that makes the gate deterministic is
precisely what hides it: the fake runner has no stdin at all.

### PS-11 provenance

Found by the live smoke script, not by unit tests — the runner seam that
makes the gate deterministic also hides process-launch failures by design.
On Windows, npm installs Pi as `pi.cmd`/`pi.ps1`, which `subprocess` with
`shell=False` cannot locate by bare name. Executable resolution therefore
goes through `shutil.which`, which honours `PATHEXT`.
