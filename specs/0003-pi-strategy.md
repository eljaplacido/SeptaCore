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
- **PS-17 (Unwanted):** If the assistant text cannot be decoded into
  `return_type`, then `PiDecodeError` shall carry the complete assistant text,
  the declared return type, and the terminating stop reason as typed
  attributes. The message may truncate for readability; the exception shall
  not discard. A model that declines to answer — naming precisely what it is
  missing, which is what Article X rule 3 requires of it — is reported through
  the same path as malformed JSON, and the strategy destroyed the only
  evidence that could tell the two apart.
- **PS-23 (Ubiquitous):** The stop reason reported under PS-17 shall be the one
  carried by the **terminating** assistant message, not by the last message that
  happened to carry text. A provider truncation that empties or replaces the
  final content block is exactly the case PS-18 names as the one real structural
  signal, and reading it off an earlier message reports a truncated turn as a
  deliberate stop — destroying the only inference PS-17 supports.
- **PS-10 (Ubiquitous):** The subprocess invocation shall be injected as a
  runner seam, so the check gate exercises the strategy with zero network
  access and zero token spend.
- **PS-11 (Unwanted):** If the Pi executable cannot be resolved on PATH,
  then the strategy shall raise `PiInvocationError` naming the executable,
  never a bare `FileNotFoundError`.

### PS-17 provenance

Found by a live run (bead septa-69), not by unit tests. The model replied
*"I need to understand the current implementation before I can... let me read
the relevant files"* and the harness raised `PiDecodeError`, discarding a
declared-uncertainty signal as malformed JSON. The reply had terminated
normally — `stopReason` of `stop`, no `errorMessage` — so it survived
extraction intact and was destroyed one call later, at the `json.loads` that
precedes decoding.

The constitutional reading is the uncomfortable part. Article X rule 3 obliges
exactly that behaviour of an agent facing an underspecified request: name what
is missing and ask, rather than answer plausibly. The model complied, and the
harness classified compliance as malformed output. Under KN-11 a contract that
cannot express what the model needs to say is a defect in the contract rather
than in the model.

**What this requirement does not do, and why.** It does not make a refusal a
distinct *type*. Doing that honestly requires admitting a typed decline
alternative into the output contract, which changes the rendered contract in
the prompt — a prompt mutation with an external experiment pinned against it,
so it is sequenced separately rather than bundled here. The alternative, a
keyword classifier over the reply text, is prohibited outright by PS-18: it
was verified against Pi's own type declarations that no structural refusal
signal exists, and a prose heuristic at a seam with no ground truth cannot be
falsified by any measurement the gate can run.

What PS-17 therefore fixes is narrower and worth stating without inflation: a
refusal remains *undecodable*, but it stops being *unobservable*. The complete
text is preserved instead of a 200-character repr embedded in a message
string, and the stop reason distinguishes a provider truncation from a model
that chose to say something else.

### PS-23 provenance

Found by adversarial review of the septa-69 implementation, before it reached a
live run — so it carries no field measurement and is not dressed as one.

`extract_assistant_message` appended a reply only when it carried text, then
read the stop reason off the last such entry. A provider that truncates by
emitting a final assistant message with an empty content block therefore
reported `stop` — a deliberate ending — for a turn that was cut off. PS-18
names `length` as the *one* structural signal that exists at this seam, and
this read it from the wrong message.

The converse case is a residual weakness and is named below rather than fixed.

## Residual weakness, stated rather than implied

**A turn with more than one text-bearing message.** PS-23 takes the stop reason
from the terminating message and the text from the last message that carried
any. When a complete answer is followed by truncated trailing prose, the pair
reports `length` against text that is the prose rather than the answer, and the
answer is lost. The harness has no structural way to know which of several
messages was intended as the reply — choosing by content is precisely what
PS-18 prohibits — so the honest behaviour is to report the turn as truncated
and preserve the whole text under PS-17. Deferred until a real stream exhibits
it; the fixture that would prove it is currently constructible only by hand.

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
