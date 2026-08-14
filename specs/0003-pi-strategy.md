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
- **PS-15 (Unwanted):** If a decoded value does not match its declared
  annotation at a leaf — a scalar of a type other than the one annotated,
  `null` where the annotation is not optional, or a JSON value that is not an
  array where a sequence is declared — then the strategy shall raise
  `PiDecodeError` naming the field path, the declared type, and the type
  received. Structure is not the contract; the annotation is (Article II
  rule 3). A decoder that validates shape alone returns an instance of the
  declared *class* whose fields hold values of the wrong *type*, and every
  caller downstream is entitled by that annotation to assume otherwise.

  Two carve-outs are normative rather than incidental, because Python's own
  type relations get both backwards. A JSON boolean shall **not** satisfy an
  `int` or `float` annotation, even though `bool` is a subclass of `int` and
  a naive `isinstance` check therefore accepts `true` for an integer field.
  An integer shall satisfy a `float` annotation, because `isinstance(1, float)`
  is `False` and JSON has one numeric type, so without this the literal `2`
  fails a `float` field. The same reasoning binds in the other direction and
  the first implementation applied it in one only: a JSON number whose value is
  integral shall satisfy an `int` annotation, so `3.0` is accepted for a `count`
  field and `3.5` is not. What the annotation constrains is the value, and
  `3.0` and `3` are the same number written twice.

  The message shall name the field path, the declared type, and the type
  received **at every rejection site**, including the one that rejects a
  non-object where a nested dataclass is declared. That site named none of the
  three, so a nested contract given a string and one given a number produced
  byte-identical diagnostics and no test covered either.
- **PS-16 (Unwanted):** If a sequence is declared and a string is received,
  then the strategy shall raise rather than iterate the value. A `str` against
  `tuple[str, ...]` yields one element per character — a plan of nineteen
  single-letter steps that satisfies every structural check and every
  `isinstance(steps, tuple)` assertion downstream. A JSON object received in
  the same position shall likewise raise rather than yield its keys and
  silently discard its values.
- **PS-17 (Unwanted):** If the assistant text cannot be decoded into
  `return_type`, then `PiDecodeError` shall carry the complete assistant text,
  the declared return type, and the terminating stop reason as typed
  attributes. The message may truncate for readability; the exception shall
  not discard. A model that declines to answer — naming precisely what it is
  missing, which is what Article X rule 3 requires of it — is reported through
  the same path as malformed JSON, and the strategy destroyed the only
  evidence that could tell the two apart.
- **PS-18 (Ubiquitous):** The strategy shall classify a response only by
  structure, never by its natural-language content. No refusal signal exists
  anywhere in the transport: `StopReason` is exactly
  `stop | length | toolUse | error | aborted`, `AssistantMessage` carries no
  refusal field, and PS-2's `--no-tools` forecloses the tool-call channel, so
  a refusal is byte-for-byte indistinguishable from a compliant answer at the
  seam. A classifier reading prose would therefore have no ground truth to be
  measured against and no way to fail visibly, which is why this is a
  prohibition rather than a preference. The one structural signal that does
  exist — a `stopReason` of `length`, meaning the provider truncated the
  response — shall be preserved under PS-17 rather than reported as a
  malformed model response.
- **PS-19 (Ubiquitous):** The rendered output contract shall state every type
  parameter of a parameterised annotation. `tuple[str, ...]` shall render as
  `tuple[str, ...]` and never as bare `tuple`; `list[X]`, `dict[K, V]`,
  `set[X]` and `Sequence[X]` shall name their parameters; a union shall name
  its operands, with `None` rendered as JSON's `null` rather than Python's
  `NoneType`; a `Literal` shall render the values it admits and an `Enum`
  subclass the values of its members. `Optional[X]` and `X | None` are the
  same annotation and shall render identically.

  The return annotation **is** the output contract (Article II rule 3), and
  the rendered contract is the only channel by which it reaches the model —
  PS-2's `--no-tools` forecloses reading the source. An annotation rendered
  without its parameters asks the model for a strictly weaker contract than
  the decoder enforces, and every resulting rejection is charged to the model
  for an omission of ours.
- **PS-20 (Unwanted):** If the decoder would reject a value at some position
  in the declared annotation, then the rendered contract shall have stated the
  constraint that rejects it. The renderer and the decoder are two walks over
  one annotation tree and shall not diverge in either direction **over the
  supported annotation set enumerated below**: no constraint shall be enforced
  that was not rendered, and no constraint shall be rendered that is not
  enforced.

  An annotation **outside** that set shall raise `UnsupportedAnnotationError`,
  naming the unsupported form, from `describe_type` and from `decode_payload`
  alike. It shall never pass through unexamined. `UnsupportedAnnotationError`
  is deliberately **not** a `PiDecodeError`: it reports a defect in an agent's
  own return annotation, not a model that answered badly, and the two must not
  reach a caller wearing one type. It is raised by the renderer as well as the
  decoder so that the defect is found before a token is spent rather than
  after.

  This shall be verified by a test that walks one shared corpus of annotations
  through both `describe_type` and `_coerce`, asserting for every supported
  form that what is rendered is what is enforced in both directions, and
  asserting the raise for forms outside the set — so the two walks cannot
  drift apart again, and the set cannot silently regrow a hole, without the
  gate turning red.

  **The corpus shall be discriminating, not merely representative.** For every
  supported form it shall carry cases whose rejected payloads fail when that
  form's branch is wrong — a form present only in cases no mutant of its branch
  can break is a guard that cannot reach the violation it guards against, and
  it certifies the branch while testing nothing about it. Concretely: an `Enum`
  shall be represented by an integer-valued member set as well as a
  string-valued one, with the JSON booleans among the integer case's rejected
  payloads; a `Literal` shall be represented over mixed member types, booleans
  included; and an `Enum` whose members are not JSON scalars shall appear among
  the forms the bound refuses. This clause is provenance rather than
  decoration: the single string-valued `Enum` case that stood here could reach
  neither of the two holes recorded below, both of which were live while this
  requirement's own guard test was green.

  **The supported set**, enumerated rather than described:

  - `Any`, and the absence of an annotation, which KN-3 degrades to `Any`:
    no contract, every payload admitted.
  - `None` / `NoneType`: JSON's `null`, and only `null`.
  - The JSON scalars `str`, `int`, `float`, `bool`, with PS-15's two numeric
    carve-outs.
  - The bare containers `list`, `tuple`, `set`, `frozenset`, `dict`: a JSON
    array (or, for `dict`, an object) with no element contract.
  - `list[X]`, `Sequence[X]`, `MutableSequence[X]`, `tuple[X, ...]`, a
    fixed-length `tuple[X1, …, Xn]`, and `dict[K, V]`, over supported
    parameters.
  - `set[X]` and `frozenset[X]` where `X` decodes to a hashable value: a
    scalar, `None`, a `Literal`, an `Enum`, or a union of those. `Any` is
    admitted here and guarded at decode time instead, where the payload is
    what decides, exactly as the unparameterised `set` is.
    `set[dict[str, int]]` is a contract no payload can satisfy — Python cannot
    put a decoded JSON object into a set — so it is outside the supported set
    rather than a runtime surprise leaking `unhashable type: 'dict'` out of a
    constructor and charging it to the model.
  - Unions in both spellings, `Optional[X]` and `X | Y`, over supported arms.
  - `Literal[…]` over JSON scalars, and `Enum` subclasses **every one of whose
    member values is a JSON scalar**. An `Enum`'s rendered contract is the
    values its members carry (PS-19), so a member holding a tuple, a list, a
    dict, or any other object renders a Python `repr` — `(1, 2) | (3, 4)` —
    that no model can emit, and the decoder then rejects every payload that
    exists. That is the `Path`/`datetime` case wearing an `Enum`, and it is
    refused the same way and from both walks, rather than rendered by `repr`
    and enforced against nothing.
  - Dataclasses whose every field annotation is itself in this set.

  Everything else is outside it, and these five are named because each was
  found passing through unexamined: `Callable`, `Mapping` and its relatives,
  `TypedDict`, `Annotated`, and unresolved type variables. So are scalar
  classes JSON has no literal for (`Path`, `datetime`, `Decimal`), whose
  decoder branch rejects every payload that can exist, and `tuple[()]`, which
  renders as bare `tuple` and enforces nothing.

  **A JSON boolean is not an integer at any site that admits a scalar.**
  PS-15's first carve-out is a property of the payload's type and not of the
  branch that happens to read it, and Python contradicts it identically at
  every such branch: `isinstance(True, int)` is `True`, `True == 1`, and
  `hash(True) == hash(1)`. `_coerce_leaf` and `_coerce_literal` each discriminate
  explicitly for that reason; the `Enum` branch did not, and `Enum.__call__`
  resolves its argument through a dict keyed by member value, so a contract
  rendered `1 | 2` returned a member for a payload of `true`. Every site that
  admits a JSON scalar shall compare the payload's type as well as its value,
  so that the constraint the contract renders is the constraint enforced.

  **Why the invariant is bounded and not absolute.** As first written it was
  an unbounded absolute and it was false at the moment it was written:
  `Callable`, `Mapping`, `TypedDict`, `Annotated` and unresolved type
  variables fell through the decoder to `return value` while the renderer
  rendered them by `repr`, so the requirement's own guard test certified a
  divergence the requirement forbids. Weakening it into vagueness would have
  made it true and useless. Bounding it keeps the property exact where it
  holds and converts the hole into an explicit refusal — a silent hole is the
  defect; a bound that raises is a bound. It also makes the unsupported set
  visible instead of latent: adding one of these annotations to a real
  contract now fails loudly at the seam instead of shipping a prompt that
  promises what nothing enforces.
- **PS-21 (State-driven):** While a rendered annotation references a
  dataclass, the contract shall render it by name, and shall expand any one
  dataclass's field list at most once per rendered contract. A self-referential
  or mutually-referential annotation shall terminate rather than render without
  bound.
- **PS-24 (Ubiquitous):** Where a field of a rendered dataclass contract
  declares a purpose — `dataclasses.field(metadata={"purpose": "…"})` — the
  rendered contract shall state that purpose on the same line as the field's
  name and type. A field that declares none shall render byte-for-byte as it
  does without this requirement, so the clause is additive and no existing
  contract changes meaning.

  **A purpose is descriptive and is enforced by nothing. PS-20's invariant does
  not extend to it, and must not be read as extending to it.** PS-20 binds the
  renderer and the decoder over **types**: no constraint enforced that was not
  rendered, and none rendered that is not enforced. A purpose string is
  documentation. Nothing validates it, no payload is ever rejected for
  contradicting one, and no mutant of the decoder can make one false. It is
  therefore outside PS-20's scope by construction, PS-20's corpus guard is not
  expected to cover it, and a later reader who conscripts it into that invariant
  would make PS-20 false in exactly the direction PS-20 was written to close —
  something rendered to the model that nothing enforces. The two live on one
  line and are two different kinds of claim: the type is a promise the decoder
  keeps, the purpose is a sentence the decoder never reads.

  **The mechanism is field metadata, and the alternative is foreclosed rather
  than merely unattractive.** `typing.Annotated` is in PS-20's unsupported set:
  `_ensure_supported` raises on it from both walks, so carrying a purpose that
  way would require re-opening a bound that exists for an unrelated and
  well-evidenced reason. `dataclasses.field(metadata=…)` is the stdlib mechanism
  for precisely this, it leaves the **annotation** untouched — so PS-19, PS-20
  and PS-21 all walk the same tree they walked before — and `describe_type`
  already iterates `fields(return_type)`, so it holds the `Field` object and its
  `.metadata` mapping without acquiring anything new.

- **PS-22 (Unwanted):** If the assistant text does not carry exactly one
  fenced block satisfying the declared contract, then the strategy shall
  refuse the reply rather than mine the text for the first block that parses.
  The reply is classified by structure alone (PS-18), on exactly these five
  branches:

  1. **Exactly one fenced block, and it satisfies the contract** — accepted,
     whatever prose surrounds it. There is one block, so there is nothing to
     choose between and nothing being mined.
  2. **Two or more fenced blocks** — `PiDecodeError`. Which block is the answer
     is precisely the ambiguity PS-18 forbids resolving by reading prose, and
     taking the first resolves it silently.
  3. **No fenced block, and the whole reply is not parseable JSON** — a
     refusal: reported through the PS-17 mechanism with the complete text and
     the terminating stop reason, and classified `refusal` rather than as a
     malformed payload.
  4. **Exactly one fenced block that fails the contract, with prose around
     it** — a refusal that hedged and illustrated: classified `refusal`,
     carrying the complete text and the underlying validation cause.
  5. **Exactly one fenced block that fails the contract, with no prose around
     it** — a decode failure, classified `decode`. The model answered; the
     answer is wrong.

  *Prose* is any non-whitespace character outside the fenced block. The bound
  is deliberately zero characters rather than a threshold, because a threshold
  would be a number nothing here measures, and because the two branches it
  separates differ only in a diagnostic attribute — both preserve the whole
  text and neither returns a value.

  `refusal` is a **structural** name — *the reply carried no payload this
  harness could use* — and never a claim about intent. PS-18 forecloses knowing
  intent, and a provider truncation lands on branch 3 exactly as a decline
  does. A `stop_reason` of `length` remains the only signal that separates
  those two, it is carried alongside the classification under PS-17, and
  nothing in this classification may be read as replacing it.

  The classification is a typed attribute on the raised error and never a
  distinct exception type. PS-17 declined to make a refusal its own type, for
  a reason that still holds: doing that honestly means admitting a typed
  decline into the rendered contract, which is a prompt mutation with an
  external experiment pinned against it. Every branch above is decided by
  counting delimiters and attempting a parse — never by reading the words.

  **Fences shall be detected line-wise.** An opening delimiter is a line whose
  first non-whitespace characters are three backticks; a closing delimiter is a
  line of backticks alone. The first implementation scanned the whole reply
  with one regular expression, so a valid payload whose *string values*
  contained three backticks was counted as carrying a fenced block and
  rejected. JSON cannot contain a raw newline inside a string, so no line of a
  JSON payload can begin with a fence delimiter; the line-wise scan is exact
  for the one thing being scanned.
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

### PS-19 / PS-21 provenance

Measured, and recounted independently for these requirements rather than taken
from the report that raised them.

`_type_name` returned `getattr(annotation, "__name__", None)` before it could
reach its `str()` fallback. Every parameterised generic in Python carries a
`__name__` equal to its bare origin, so the first branch always won and the
parameters were discarded before rendering. The contract Pi actually received
for `TaskPlan` was 158 characters and read `- steps: tuple` /
`- open_questions: tuple`. The element type was never stated. `Optional[X]`
rendered as the bare word `Optional` with no operand at all, while the same
type spelled `X | None` rendered correctly — by accident, because
`types.UnionType` has no `__name__`.

Every `plan.json` preserved under agentlab's workdirs was re-walked on
2026-08-13 and every violation classified by kind:

| screen | plans | unparseable | typed.json | violating runs | container | element | scalar |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 26-septacore-smoke | 1 | 0 | 1 | 1 | 0 | 1 | 0 |
| 27-septacore-model-screen | 38 | 1 | 37 | 13 | 0 | 18 | 0 |
| 28-septacore-model-screen-pinned | 38 | 1 | 37 | 14 | 0 | 21 | 0 |

**Container-type violations: 0 of 75. Scalar-field violations: 0 of 75.
Element-type violations: 28 of 28 violating runs** (40 field-level violations,
since a run may violate both sequence fields). Every model, in every run, was
handed a JSON array where an array was asked for, and violated only the
constraint that was never rendered. Not one violation is of a stated
constraint.

The upper bound on prompt-defect attribution is therefore 100% and is
established. **The lower bound is unmeasured and is not asserted here.** A
model shown `tuple[str, ...]` might still emit objects, and nothing in the
preserved artifacts can say so; only a counterfactual — same models, same
fixture, corrected renderer — settles the causal share. Until that runs, the
honest report of the residual model-error share is *unknown*, not *zero*.

**A fix to PS-19 alone re-points the defect rather than removing it, and that
is stated here rather than discovered later.** Rendering the parameters
honestly means the model is now shown constraints the decoder may not enforce
in the same places, in both directions. Binding the renderer and the decoder to
one walk over one annotation set is a separate requirement, sequenced next, and
until it lands this file makes no claim that the two agree.

**PS-20 is what closes the re-pointing PS-19 opened**, and both divergence
directions were confirmed by execution against the working tree before the fix:
`tuple[str, int]` given `["a", 1]` raised `$.pair[1]: expected str, got int` — a
**valid** payload rejected — while `str | None` given `12345` returned `12345`
unvalidated. Render the first honestly and the harness promises what it
rejects; render the second honestly and it promises what it does not enforce.

### PS-20 Enum provenance

Found by adversarial certification of the PS-20 implementation itself, so this
carries no field measurement and is not dressed as one. Both holes were
confirmed by direct execution against the working tree before the fix, and both
were live while PS-20's own corpus guard was green.

`describe_type(Level)` for `class Level(Enum): LOW = 1; HIGH = 2` rendered
``Return a JSON value of type `1 | 2`.`` and `decode_payload("true", Level)`
returned `<Level.LOW: 1>`. The contract stated two integers and the decoder
admitted a boolean — PS-20's divergence, in the one branch that reads a scalar
without comparing its type, and the same `isinstance(True, int)` conflation
that `_coerce_leaf` and `_coerce_literal` were each written to defeat.

`describe_type` for an `Enum` whose members hold tuples rendered
``Return a JSON value of type `(1, 2) | (3, 4)`.`` — a Python `repr` presented
to the model as a JSON contract — and `decode_payload("[1, 2]", …)` then
rejected it, as it rejects every payload that can be written, because a JSON
array decodes to a `list` and no `list` is a member value. Rendered and
enforced diverge in both directions at once, which is precisely what
`_ensure_supported` exists to refuse; it admitted any `Enum` subclass without
looking at what its members hold.

**The root finding is the third one, and it is about the guard rather than the
code.** PS-20 mandates a corpus test as its defence against exactly this drift,
and that corpus carried one `Enum` case, `Color`, with string-valued members.
No mutant of the integer path and no non-scalar member set is reachable from a
string-valued `Enum`, so the guard certified a branch it could not exercise.
Both holes above sat inside the coverage that requirement claimed. The corpus
clause added to PS-20 above is the requirement that was missing; the widened
corpus is its test.

PS-21 is design review, not a field failure, and is stated as such. The cost
was quantified before the mechanism was chosen: PS-19 costs **+20 characters**
on the only contract that exists (158 -> 178), which is +1.10% of the payload
that rendered at the time — [reading: septacore/payload-chars@2026-08-13](../FIGURES.md),
from the root `C:\Users\35845\SeptaCore` at commit `4df24cc` — and **exactly
zero** against the system prompt, because `describe_type` is reached from
`render_payload` and never from `render_system_prompt`. The
[figure: system_prompt.ceiling](../FIGURES.md)-character ceiling is a bound on
the system prompt and cannot be moved by this change; the payload has no
enforced ceiling at all.

*Both figures in that sentence were defective and in opposite ways, which is why
they are cited rather than restated now. The `1,818` was published in the present
tense with no date and no root, and had been superseded by the very fix this
paragraph describes. The `~10,477` was **correct**, and was worse for it: it was
published with no derivation and no command, and it reconstructs only through
`len(inspect.getdoc(TriageAgent))` — one character added to that class docstring
falsified it silently, which is now a RED stage
(`python -m septacore.figures --check`). SPEC-0015's sixth catalogued defect.* Twenty characters is not a cost worth weighing against a contract the
model cannot see. What PS-21 bounds is the failure mode that *is* unbounded: a
self-referential annotation rendering forever. Nested dataclasses are rendered
by name and not expanded inline, because `TriageAgent.plan_task -> TaskPlan` is
the only `@generative` method in the repository and all five of `TaskPlan`'s
fields are builtin leaves — inline expansion has zero call sites today and
would be untested speculative machinery (Article VIII).

**The omission this records.** The defect was discovered during the PS-15 work,
written down in this file as *"filed separately rather than bundled here"*, and
then not filed. A defect that is admitted in a specification and tracked
nowhere is worse than one nobody noticed, because the admission reads as
provenance for work that does not exist. That is the provenance for these three
requirements as much as the renderer is.

### PS-24 provenance

Measured, and the measurement is the whole of the argument — this requirement
would not survive a design review on plausibility alone, because the obligation
it moves was already stated.

An external benchmark ran SeptaCore against a raw-Pi control on a fixture whose
bead names a specification the `--no-tools` agent cannot open (PS-2). The correct
behaviour is the one `plan_task` already describes: record the unverifiable
assumption in `open_questions` and plan anyway. The arms scored **0.10
(SeptaCore) against 0.90 (pi_raw)** over **8 discordant pairs**, exact
**p = 0.0078**. **Nine of SeptaCore's ten failures were the same failure** — the
unreadable provenance was not flagged. The control's entire advantage was **one
sentence stating what the field is for, placed in its output contract**.

**The finding is not that the obligation was missing.** It was verified against
this working tree before this requirement was written:
`inspect.getdoc(TriageAgent.plan_task)` is 1,057 characters and carries a
534-character paragraph on `open_questions` including the phrase *"an interface
you could not inspect"*, which is this fixture's case named almost exactly; and
that docstring reaches the model intact, because `GenerativeCall.instruction`
**is** the docstring and `render_payload` emits it. SeptaCore's arm was told
**more** than the control, not less, and lost 1 to 9.

What the measurement therefore isolates is placement:

> An obligation stated in the **instruction** is weaker than the same obligation
> stated at the point of the **output contract**. A paragraph roughly a thousand
> characters upstream lost to one sentence beside the field.

That is a property of the rendered contract, which is why it lands here beside
PS-19 and PS-20 rather than in a docstring style note. PS-19 established that the
rendered contract is the model's only channel for what a field *is*; PS-24 says
the same channel carries what a field is *for*.

**Every field gets a purpose, not only `open_questions`.** A mechanism exercised
on one field is a mechanism with one test, and the benchmark can only attribute
across fields if the treatment is uniform. Each is held to one sentence: the
control's advantage came from one sentence, so length is not the lever, and the
text is injected on every call.

**`plan_task`'s docstring is deliberately left exactly as it is**, including the
`open_questions` paragraph that PS-24 now partially duplicates at the contract.
This is about measurement, not tidiness. Adding the purpose at the contract while
also shortening the instruction would change two things at once, and the next
benchmark round could attribute the result to neither. The duplication is a known
cost, carried on purpose, and deduplicating it is a separate change sequenced
after a run that can measure it. It is not an oversight and must not be tidied
away as one.

**Cost, measured rather than estimated**, from the root
`C:\Users\35845\SeptaCore` on 2026-08-14, by the snippet ADR-0007 publishes for
this purpose (`TriageAgent.plan_task` against bead `septa-32`):

| quantity | before PS-24 | after PS-24 | delta |
| :--- | ---: | ---: | ---: |
| `len(describe_type(TaskPlan))` | 178 | 533 | +355 |
| `len(render_payload(call))` | 1,838 | 2,193 | +355 |
| `len(render_system_prompt(call))` | 8,374 | 8,374 | 0 |
| system prompt + payload, per call | 10,212 | 10,567 | +355 |

The system prompt is unmoved and must be: `describe_type` is reached from
`render_payload` and never from `render_system_prompt`, exactly as PS-21 records
for PS-19's twenty characters. The whole cost lands on the payload, which has no
enforced ceiling, and the
[figure: system_prompt.ceiling](../FIGURES.md)-character bound is untouched.

**+355 characters, +3.5% of everything injected per call.** Three of those
numbers are path- and tree-dependent and none of them is a constant: the payload
moves with the repository path (ADR-0007), and the system prompt moves whenever
`MEMORY.md`, `USER.md` or `llms.txt` does, which is why the total measured here
is 10,212 and not any of the totals earlier summaries carried. The two rows
that move were re-measured in this tree rather than carried forward, which is
the rule this whole sequence exists to apply. They are recorded with
their root, their date and their command for that reason, and they are not
published as figures, because a figure is recomputed every gate run and these
describe one call against one bead.

**One thing is deliberately not recorded in `specs/readings.jsonl`, and the
omission is named rather than papered over.** The benchmark run above is exactly
the shape FG-5 reserves for a dated reading — another harness, a past run, not
recomputable from this tree — but the run's own date and the command that
produced it were not supplied with the result. Dating it today would be a
fabricated provenance, which is worse than an uncited number, so it is quoted
here in full and the missing inputs are stated: the run date and the invocation.
Recording it is a follow-up that needs those two facts and nothing else.

### PS-22 provenance

Found by adversarial review of the septa-69 implementation, before it reached a
live run — so it carries no field measurement and is not dressed as one.

`_FENCE.search` scans the whole reply, so a decline that *illustrates* its point
with a fenced JSON block was decoded into a fully-typed `TaskPlan` and returned
as the model's answer, with no error and no evidence retained. That is the
precise inverse of the failure PS-17 was written for: there, a refusal was
reported as malformed JSON; here, a refusal is reported as a plan.

**The first fix over-rejected, and this records that rather than hiding it.**
It closed the hole with "the fence must be the whole reply", which also
rejected the ordinary case of a correct payload preceded by a courtesy
sentence — the way models wrap JSON constantly. Three independent adversarial
reviews returned that as a live-run hazard before it reached a live run: a
harness that refuses `Sure! Here you go:` followed by one compliant block
depresses live runs for a reason unrelated to correctness, and depresses them
silently, since every such rejection looks like a model that failed.

**How often either case happens is unmeasured**, in both directions — the
preserved workdirs keep the decoded `plan.json`, not the raw assistant text, so
neither frequency is recoverable from the artifacts that exist. The five
branches are therefore chosen on structure rather than on frequency. Where a
reply carries **one** block there is nothing to choose between, so accepting it
is not mining; where it carries **two** there is, and PS-18 forbids choosing by
prose, so it is refused. That line is drawn by counting, which is the only
instrument this seam has.

**The cost is stated plainly, because it is the original defect narrowed and
not removed.** A decline whose illustrative block happens to satisfy the
contract is accepted again under branch 1 — exactly the septa-69 case above,
if the model illustrates with a *valid* `TaskPlan` rather than a sketch. What
branch 4 buys is the far commoner shape, where the illustration is a sketch and
fails the contract: that is now a classified refusal carrying the text and the
validation cause, rather than either a mined answer or an anonymous decode
error. Removing the residue entirely requires the typed decline PS-17 declined
to add, and it is still declined here, for the same reason and with the same
experiment pinned against it.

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

**An unsupported annotation is a defect the gate cannot see until it runs.**
PS-20 now enumerates the supported set and raises `UnsupportedAnnotationError`
for anything outside it, which closes the silent divergence that stood here
before — `Callable`, `Mapping`, `TypedDict`, `Annotated` and unresolved type
variables were rendered by `repr` and not enforced at all. What remains is that
the bound is enforced at call time rather than at class-definition time: an
agent may declare `-> SomeTypedDict` and the gate will not object until
`describe_type` or `decode_payload` reaches that annotation. A static walk over
every `@generative` return annotation at import or at gate time would move the
failure earlier; it is not built, because the sole generative return type in
this repository is `TaskPlan` and machinery with one call site would be
untested speculation (Article VIII).

**A JSON object cannot key a non-string dict.** `dict[K, V]` is enforced, and
JSON object keys are always strings, so `dict[int, str]` is a contract no
payload can satisfy. The decoder rejects it at the key rather than pretending;
it is named here because the rejection is a property of JSON, not a model
failure, and the diagnostic should not be read as one.

**A turn with more than one text-bearing message.** PS-23 takes the stop reason
from the terminating message and the text from the last message that carried
any. When a complete answer is followed by truncated trailing prose, the pair
reports `length` against text that is the prose rather than the answer, and the
answer is lost. The harness has no structural way to know which of several
messages was intended as the reply — choosing by content is precisely what
PS-18 prohibits — so the honest behaviour is to report the turn as truncated
and preserve the whole text under PS-17. Deferred until a real stream exhibits
it; the fixture that would prove it is currently constructible only by hand.

### PS-15 provenance

Measured, not reasoned. An external benchmark (agentlab, ADR-0008) drove
`TriageAgent -> PiStrategy -> Pi` across two fifty-run model screens on
2026-08-11. Twelve runs per screen died in `PiInvocationError` before reaching
the decoder, leaving **38** that reached it. Of those, **37 decoded
successfully** and one was not valid JSON. Of the 37, **13** on one screen and
**14** on the other carried values that violate the annotations `TaskPlan`
itself declares — `steps: tuple[str, ...]` and `open_questions: tuple[str, ...]`
holding lists of objects. **The decoder rejected none of them.** Permissiveness
against a known-violating payload was 100%: 13 of 13, and 14 of 14.

`typed_ok=True` was therefore never evidence of a typed plan. It was evidence
that a `TaskPlan` had been *constructed*, which the shipped decoder can do from
almost any JSON object carrying the right keys. The artifacts are the decoded
objects themselves rather than a reconstruction: each run's `workdir/plan.json`
and the post-decode `workdir/typed.json`.

**A figure in circulation is wrong and this specification does not repeat it.**
The violation count is 13/14 of 37, not 26 of 38. Recounted independently over
the preserved workdirs, 26 is the count of *well-typed* plans under the
benchmark's own predicate, and that predicate omits `open_questions` entirely —
which is why the benchmark reports 11 violations for the screen where the full
annotation set gives 14. The three-run gap is exactly the runs that violate
`open_questions` and nothing else. Two measurements of different properties,
one of them the arithmetic complement of the other, were being quoted as the
same number.

One honest qualifier belongs here, and it is larger than a qualifier. The
harness stated the contract incompletely in the same runs: `describe_type`
rendered `tuple[str, ...]` as bare `tuple`, so the prompt asked for a `tuple`
and never named the element type. **The recount under PS-19 shows that every
one of the 28 violating runs violated only that unrendered clause, and none
violated any constraint the prompt did state.** These measurements are
therefore not evidence that models violate declared contracts; the violated
clause was not in the contract. What survives, and survives intact, is the
property this requirement is actually about: the decoder accepted every plan
the checks reject — 75 of 75 decoded, 28 of them violating the annotations
`TaskPlan` declares, permissiveness 1.00 — which is a defect in `_coerce`
whatever the model was told.

An earlier revision of this paragraph said the renderer correction "is filed
separately rather than bundled here", and nothing was filed. It is now PS-19,
and PS-15 is downstream of it: tightening the decoder while the prompt still
says `tuple` converts a silent wrong answer into a loud rejection of a
defensible one, which moves the failure rather than removing it.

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
