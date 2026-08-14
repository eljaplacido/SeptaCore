"""LLM strategy adapters — the only seam between typed code and inference.

`PiStrategy` (SPEC-0003) bridges a `GenerativeCall` to the locally installed
Pi terminal agent. Everything about the invocation is deterministic and
unit-testable: the subprocess itself is injected as a runner seam, so the
check gate exercises this module with no network access (PS-10).
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping, MutableSequence, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from types import UnionType
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

from septacore.agents.base import GenerativeCall

# PS-2: constitutionally required flags. --no-tools makes side effects
# physically impossible during generation (AGENTS.md, Article II rule 5);
# --no-session keeps hot memory ephemeral; --no-skills stops ambient skill
# discovery from mutating a prompt that must derive solely from docstrings.
REQUIRED_FLAGS: tuple[str, ...] = (
    "--print",
    "--mode",
    "json",
    "--no-tools",
    "--no-session",
    "--no-skills",
)

# PS-22: fences are markdown, so they are detected the way markdown defines
# them -- a delimiter opens a line. One regular expression over the whole reply
# counted three backticks inside a JSON *string value* as a delimiter and
# refused a valid payload for quoting a code fence. JSON forbids a raw newline
# inside a string, so no line of a payload can begin with one.
_OPENING_FENCE = re.compile(r"^\s*`{3,}")
_CLOSING_FENCE = re.compile(r"^\s*`{3,}\s*$")

# PS-22: the two structural verdicts a rejected reply can carry. Neither is a
# distinct exception type: PS-17 declined to make a refusal its own type, and
# both are decided by counting delimiters and attempting a parse, never by
# reading the words (PS-18).
REFUSAL = "refusal"
DECODE = "decode"

# PS-16: annotation forms the decoder walks as sequences.
_SEQUENCE_ORIGINS: tuple[Any, ...] = (Sequence, MutableSequence)

# PS-15: the JSON scalars, and the containers that declare a shape without
# naming an element type.
_SCALARS: tuple[type, ...] = (str, int, float, bool, type(None))
_BARE_CONTAINERS: tuple[type, ...] = (list, tuple, set, frozenset, dict)

# PS-24: the field-metadata key carrying what a field is FOR. Descriptive, and
# enforced by nothing -- PS-20's rendered-exactly-when-enforced invariant is
# over TYPES and does not reach it.
PURPOSE = "purpose"



# MC-1: subscription provider with reasoning models, usable unattended.
DEFAULT_PROVIDER = "opencode-go"
DEFAULT_MODEL = "deepseek-v4-pro"

# MC-3: mirrors the variables Pi itself reads. Providers deliberately absent
# authenticate by other means (github-copilot uses OAuth) or are operator
# defined in models.json (a local GX10 endpoint), so MC-5 exempts them.
CREDENTIAL_ENV: dict[str, tuple[str, ...]] = {
    "anthropic": ("ANTHROPIC_OAUTH_TOKEN", "ANTHROPIC_API_KEY"),
    "google": ("GEMINI_API_KEY",),
    "groq": ("GROQ_API_KEY",),
    "huggingface": ("HF_TOKEN",),
    "mistral": ("MISTRAL_API_KEY",),
    "openai": ("OPENAI_API_KEY",),
    "opencode": ("OPENCODE_API_KEY",),
    "opencode-go": ("OPENCODE_API_KEY",),
    "openrouter": ("OPENROUTER_API_KEY",),
    "xai": ("XAI_API_KEY",),
    "zai": ("ZAI_API_KEY",),
}


class PiInvocationError(RuntimeError):
    """Pi failed to produce a usable response (PS-6, PS-7)."""


class MissingCredentialError(RuntimeError):
    """The resolved provider has no credential in the environment (MC-4)."""


class UnsupportedAnnotationError(TypeError):
    """PS-20: the annotation is outside the set SPEC-0003 enumerates.

    Deliberately NOT a `PiDecodeError`. This reports a defect in an agent's own
    return annotation -- a form the harness cannot both render and enforce, so
    the prompt would promise what nothing checks -- and not a model that
    answered badly. The two must not reach a caller wearing one type.

    Raised by `describe_type` as well as by `decode_payload`, so the defect
    surfaces before a token is spent rather than after.
    """


@dataclass(frozen=True)
class ModelConfig:
    """Resolved provider and model for one strategy instance."""

    provider: str
    model: str


def resolve_model_config(
    provider: str | None = None,
    model: str | None = None,
    env: Mapping[str, str] | None = None,
) -> ModelConfig:
    """MC-1/MC-2: explicit argument, then environment, then defaults."""
    environment = os.environ if env is None else env
    return ModelConfig(
        provider=provider or environment.get("SEPTACORE_PROVIDER") or DEFAULT_PROVIDER,
        model=model or environment.get("SEPTACORE_MODEL") or DEFAULT_MODEL,
    )


def require_credentials(provider: str, env: Mapping[str, str]) -> None:
    """MC-4/MC-5: fail before launching Pi when no credential is present."""
    accepted = CREDENTIAL_ENV.get(provider)
    if not accepted:
        return
    if any(env.get(name) for name in accepted):
        return
    raise MissingCredentialError(
        f"provider {provider!r} needs one of {', '.join(accepted)} in the "
        "environment; set it, or choose another provider with "
        "SEPTACORE_PROVIDER/SEPTACORE_MODEL"
    )


class PiDecodeError(RuntimeError):
    """Pi's response could not be decoded into the declared return type (PS-9).

    PS-17: the exception carries the evidence rather than a prefix of it. A
    model that declines to answer — which Article X rule 3 obliges it to do
    when a request is underspecified — terminates normally and arrives here
    looking exactly like malformed JSON, so the text and the stop reason are
    the only things a caller can reason about afterwards.

    ``stop_reason`` is evidence, not a verdict. A value of ``stop`` means the
    model ended its turn deliberately; it does NOT mean the response was a
    refusal, because prose, broken JSON and unexpected formatting all end the
    same way. The one inference it does support is negative and structural:
    ``length`` means the provider truncated the response, so the payload was
    never the model's finished answer. Classifying anything finer would mean
    reading the prose, which PS-18 prohibits.

    PS-22: ``classification`` is ``refusal`` when the reply carried no payload
    at all, or carried one that failed the contract with prose around it, and
    ``decode`` when the model answered and the answer was wrong. It is a
    structural verdict — delimiters counted, a parse attempted — and never a
    reading of the prose, which is why it is an attribute here rather than a
    distinct exception type. ``refusal`` names a shape, not an intent: a
    provider truncation reaches it exactly as a decline does, and
    ``stop_reason`` remains the only thing that separates those two.
    """

    def __init__(
        self,
        message: str,
        *,
        assistant_text: str = "",
        return_type: Any = None,
        stop_reason: str | None = None,
        classification: str = DECODE,
    ) -> None:
        super().__init__(message)
        self.assistant_text = assistant_text
        self.return_type = return_type
        self.stop_reason = stop_reason
        self.classification = classification


@dataclass(frozen=True)
class RunnerResult:
    """Captured output of one Pi process."""

    exit_code: int
    stdout: str
    stderr: str = ""


Runner = Callable[[Sequence[str]], RunnerResult]


def resolve_executable(executable: str) -> str:
    """PS-11: absolute path to *executable*, honouring PATH and PATHEXT.

    npm installs Pi as ``pi.cmd``/``pi.ps1`` on Windows, which CreateProcess
    cannot find by bare name; ``shutil.which`` applies PATHEXT for us.
    """
    resolved = shutil.which(executable)
    if resolved is None:
        raise PiInvocationError(
            f"could not find the {executable!r} executable on PATH; "
            "install the Pi agent or set PiStrategy(executable=...)"
        )
    return resolved


def subprocess_runner(command: Sequence[str]) -> RunnerResult:
    """Default runner: execute Pi as a real subprocess."""
    argv = [resolve_executable(command[0]), *command[1:]]
    completed = subprocess.run(
        argv,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        check=False,
        # PS-14: Pi blocks indefinitely on an open stdin, so an inherited one
        # turns every generative call into a hang with no diagnostic -- in CI,
        # cron, or any parent that keeps stdin open. The payload travels as a
        # file (PS-4); the child has nothing to read.
        stdin=subprocess.DEVNULL,
    )
    return RunnerResult(
        exit_code=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )


@dataclass
class PiStrategy:
    """LLMStrategy backed by the Pi terminal agent (SPEC-0003)."""

    repo_root: Path
    provider: str | None = None
    model: str | None = None
    executable: str = "pi"
    # MC-6: the environment is injected state, never read from a global at
    # call time, so configuration is inspectable and testable.
    env: Mapping[str, str] = field(default_factory=lambda: dict(os.environ), repr=False)
    runner: Runner = field(default=subprocess_runner, repr=False)

    @property
    def config(self) -> ModelConfig:
        """MC-1/MC-2: the resolved provider and model for this instance."""
        return resolve_model_config(self.provider, self.model, self.env)

    def build_command(
        self, call: GenerativeCall, payload_path: Path, system_prompt_path: Path
    ) -> list[str]:
        """PS-2/PS-3/PS-4/PS-12: the exact argv for one invocation.

        Both prompts travel as file paths: the shell corrupts inline JSON,
        and any newline inside an argv value makes Pi exit silently.
        """
        config = self.config
        return [
            self.executable,
            *REQUIRED_FLAGS,
            "--provider",
            config.provider,
            "--model",
            config.model,
            "--system-prompt",
            str(system_prompt_path.resolve()),
            f"@{payload_path.resolve()}",
        ]

    def render_system_prompt(self, call: GenerativeCall) -> str:
        """PS-3/PS-13: class docstring, anchored by core memory and repo map."""
        blocks = [call.system_prompt]
        if call.core_memory:
            blocks.append(call.core_memory)
        if call.repo_map:
            blocks.append(call.repo_map)
        return "\n\n".join(block for block in blocks if block)

    def render_payload(self, call: GenerativeCall) -> str:
        """PS-4: instruction, arguments, state, and the output contract."""
        return "\n".join(
            [
                f"# Task: {call.agent_name}.{call.method_name}",
                "",
                call.instruction,
                "",
                "## Arguments",
                "",
                _json_block(call.arguments),
                "",
                "## Agent state",
                "",
                _json_block(call.state),
                "",
                "## Output contract",
                "",
                describe_type(call.return_type),
                "",
                "Reply with that JSON object and nothing else.",
                "",
            ]
        )

    def write_payload(self, call: GenerativeCall) -> Path:
        """PS-4: persist the payload under history/ and return its path."""
        return self._write_artifact(call, "prompt", self.render_payload(call))

    def write_system_prompt(self, call: GenerativeCall) -> Path:
        """PS-3: persist the system prompt under history/ and return its path."""
        return self._write_artifact(call, "system", self.render_system_prompt(call))

    def _write_artifact(self, call: GenerativeCall, kind: str, body: str) -> Path:
        history = self.repo_root / "history"
        history.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S_%f")
        path = history / f"{stamp}_{call.agent_name}_{call.method_name}_{kind}.md"
        path.write_text(body, encoding="utf-8")
        return path

    def complete(self, call: GenerativeCall) -> Any:
        """PS-1: run Pi and decode its answer into call.return_type."""
        require_credentials(self.config.provider, self.env)
        payload_path = self.write_payload(call)
        system_prompt_path = self.write_system_prompt(call)
        result = self.runner(
            self.build_command(call, payload_path, system_prompt_path)
        )
        if result.exit_code != 0:
            raise PiInvocationError(
                f"pi exited {result.exit_code}: {result.stderr.strip() or 'no stderr'}"
            )
        # PS-17: bind the reply before decoding. Nesting the extraction inside
        # the decode call discarded the stop reason at the one seam that
        # observed it, which is what made a provider-truncated payload
        # indistinguishable from a model that answered in prose.
        reply = extract_assistant_message(result.stdout)
        return decode_payload(
            reply.text, call.return_type, stop_reason=reply.stop_reason
        )


@dataclass(frozen=True)
class AssistantReply:
    """PS-17: the final assistant text and how the turn terminated."""

    text: str
    stop_reason: str | None = None


def extract_assistant_message(stdout: str) -> AssistantReply:
    """PS-5/PS-6/PS-17: last assistant reply, or raise on a reported error.

    Pi reports API failures inside the event stream while still exiting 0,
    so the stream is the only trustworthy health signal.

    PS-23: the stop reason belongs to the message that TERMINATED the turn,
    which is not always the last one carrying text. A provider that truncates
    after the final content block emits a terminating message with `length`
    and no text; reading the reason off the last text-bearing message reported
    that as a deliberate `stop`, destroying the one structural inference PS-18
    says exists here.
    """
    text_seen: str | None = None
    terminating_stop: str | None = None
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = event.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        error = message.get("errorMessage")
        if error or message.get("stopReason") == "error":
            raise PiInvocationError(error or "pi reported stopReason=error")
        # Only messages that declare one, so a partial event without the field
        # cannot erase the terminating reason.
        if "stopReason" in message:
            terminating_stop = message["stopReason"]
        text = "".join(
            part.get("text", "")
            for part in message.get("content", [])
            if isinstance(part, dict) and part.get("type") == "text"
        )
        if text:
            text_seen = text
    if text_seen is None:
        raise PiInvocationError("pi produced no assistant message")
    return AssistantReply(text=text_seen, stop_reason=terminating_stop)


def extract_assistant_text(stdout: str) -> str:
    """PS-5/PS-6: the text of the final assistant message.

    Deliberately unchanged in signature and behaviour. A refusal terminates
    normally and must travel through here untouched: this is the seam an
    external consumer uses to record what the model actually emitted,
    independently of whether it could be decoded (PS-18).
    """
    return extract_assistant_message(stdout).text


@dataclass(frozen=True)
class FencedReply:
    """PS-22: a reply's structure, counted rather than read.

    ``prose`` is every line outside a fenced block, delimiters excluded. Any
    non-whitespace character in it is prose; the bound is deliberately zero
    characters rather than a threshold, because a threshold would be a number
    nothing here measures.
    """

    blocks: tuple[str, ...]
    prose: str


def scan_fences(text: str) -> FencedReply:
    """PS-22: markdown fences, detected the way markdown defines them.

    A delimiter opens a line: a closing one is backticks alone, an opening one
    may carry an info string (```` ```json ````). The previous scan was one
    regular expression over the whole reply, so three backticks inside a JSON
    string value counted as a delimiter and a valid payload that quoted a code
    fence was refused. JSON forbids a raw newline inside a string, so no line
    of a payload can begin with a delimiter and this scan is exact for the one
    thing it scans.
    """
    blocks: list[str] = []
    body: list[str] = []
    prose: list[str] = []
    inside = False
    for line in text.splitlines():
        if inside:
            if _CLOSING_FENCE.match(line):
                blocks.append("\n".join(body))
                body, inside = [], False
            else:
                body.append(line)
        elif _OPENING_FENCE.match(line):
            inside = True
        else:
            prose.append(line)
    if inside:
        # An unclosed fence still declares a block; the reply was cut off.
        blocks.append("\n".join(body))
    return FencedReply(blocks=tuple(blocks), prose="\n".join(prose).strip())


def decode_payload(text: str, return_type: Any, *, stop_reason: str | None = None) -> Any:
    """PS-8/PS-9: decode fenced-or-bare JSON into the declared type.

    PS-17: every failure path attaches the complete text. The message keeps its
    200-character prefix because a diagnostic nobody can read is its own
    defect; the exception keeps everything.

    PS-20: an annotation outside the supported set raises
    `UnsupportedAnnotationError` before any payload is examined. It is not a
    `PiDecodeError`: it reports a defect in an agent's own return annotation,
    not a model that answered badly.

    PS-22: the reply is classified by structure alone, on five branches. One
    fenced block satisfying the contract is the answer whatever prose surrounds
    it -- there is one block, so nothing is being chosen between and nothing is
    being mined. Two or more is the ambiguity PS-18 forbids resolving by
    reading prose, and taking the first resolves it silently. No block and no
    parseable reply is a refusal; one failing block with prose around it is a
    refusal that hedged and illustrated, carrying the validation cause; one
    failing block alone is a model that answered wrongly.

    The first implementation of PS-22 demanded that the fence BE the whole
    reply, which also refused the ordinary courtesy sentence in front of a
    compliant block -- closing a real hole with a hammer far larger than the
    hole, and depressing live runs for a reason unrelated to correctness.
    """

    def _fail(message: str, classification: str = DECODE) -> PiDecodeError:
        return PiDecodeError(
            message,
            assistant_text=text,
            return_type=return_type,
            stop_reason=stop_reason,
            classification=classification,
        )

    _ensure_supported(return_type)
    expected = _type_name(return_type)
    reply = scan_fences(text)
    if len(reply.blocks) > 1:
        raise _fail(
            f"expected one JSON object matching {expected}; the "
            f"reply carries {len(reply.blocks)} fenced blocks: {text[:200]!r}"
        )
    candidate = reply.blocks[0] if reply.blocks else text.strip()
    try:
        raw = json.loads(candidate)
    except json.JSONDecodeError as exc:
        if not reply.blocks:
            # Branch 3. A decline and a truncated object reach this the same
            # way, which is the point: nothing here reads the difference.
            raise _fail(
                f"expected JSON matching {expected}; the reply carries no "
                f"fenced block and is not JSON: {text[:200]!r}",
                REFUSAL,
            ) from exc
        raise _fail(
            f"expected JSON matching {expected}, got: {text[:200]!r}",
            REFUSAL if reply.prose else DECODE,
        ) from exc
    try:
        return _coerce(raw, return_type)
    except (TypeError, ValueError) as exc:
        raise _fail(
            f"could not build {expected}: {exc}",
            REFUSAL if reply.blocks and reply.prose else DECODE,
        ) from exc


def _unsupported(annotation: Any, path: str, reason: str = "") -> UnsupportedAnnotationError:
    """PS-20: refuse a form, naming it, rather than passing it through."""
    detail = f" ({reason})" if reason else ""
    return UnsupportedAnnotationError(
        f"{path}: {annotation!r} is outside the annotation set SPEC-0003 PS-20 "
        f"supports{detail}; the rendered contract and the decoder would diverge "
        "for it, so it is refused rather than rendered by repr and enforced by "
        "nothing"
    )


def _ensure_supported(annotation: Any, path: str = "return", seen: set[Any] | None = None) -> None:
    """PS-20: walk the annotation tree and refuse anything outside the set.

    The invariant PS-20 states -- rendered exactly when enforced -- was an
    unbounded absolute and was false as written, because `Callable`, `Mapping`,
    `TypedDict`, `Annotated` and unresolved type variables reached `_coerce`'s
    final `return value` while `_type_name` rendered them by `repr`. This walk
    is what converts that unbounded false absolute into a bounded true one.

    `seen` bounds recursion the way PS-21 bounds rendering: a self-referential
    dataclass is visited once.
    """
    seen = set() if seen is None else seen
    if annotation is Any or annotation is None or annotation is type(None):
        return
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is None:
        if isinstance(annotation, type):
            if annotation in _SCALARS or annotation in _BARE_CONTAINERS:
                return
            if is_dataclass(annotation):
                if annotation in seen:
                    return
                seen.add(annotation)
                hints = get_type_hints(annotation)
                for declared in fields(annotation):
                    _ensure_supported(
                        hints.get(declared.name, Any), f"{path}.{declared.name}", seen
                    )
                return
            # A TypedDict is a `type` that no class check may be run against,
            # so asking is itself the leak this refusal exists to prevent.
            try:
                is_enum = issubclass(annotation, Enum)
            except TypeError:
                is_enum = False
            if is_enum:
                # PS-20: an Enum's contract is the values of its members, so
                # a member holding something JSON has no literal for renders a
                # Python repr -- `(1, 2) | (3, 4)` -- that no model can emit,
                # and `_coerce_enum` then rejects every payload that exists.
                # That is `Path`'s case wearing an Enum, refused the same way.
                for member in annotation:
                    if not isinstance(member.value, _SCALARS):
                        raise _unsupported(
                            annotation,
                            path,
                            "an Enum member value must be a JSON scalar",
                        )
                return
        raise _unsupported(annotation, path)
    if origin is Literal:
        for admissible in args:
            if admissible is not None and not isinstance(admissible, (str, int, float, bool)):
                raise _unsupported(annotation, path, "a Literal admits JSON scalars only")
        return
    if _is_union(origin):
        for arm in args:
            _ensure_supported(arm, path, seen)
        return
    if origin is tuple:
        # `tuple[()]` renders as bare `tuple` and enforces nothing. Python
        # 3.11+ spells its arguments `()`; 3.10 spells them `((),)`.
        if not args or args == ((),):
            raise _unsupported(annotation, path, "the empty tuple states no contract")
        for item in args:
            if item is not Ellipsis:
                _ensure_supported(item, f"{path}[]", seen)
        return
    if origin is list or origin in _SEQUENCE_ORIGINS:
        for item in args:
            _ensure_supported(item, f"{path}[]", seen)
        return
    if origin in (set, frozenset):
        for item in args:
            _ensure_supported(item, f"{path}[]", seen)
            if not _hashable_from_json(item):
                raise _unsupported(
                    annotation, path, "a set element must decode to a hashable value"
                )
        return
    if origin is dict:
        for item in args:
            _ensure_supported(item, f"{path}[]", seen)
        return
    raise _unsupported(annotation, path)


def _hashable_from_json(annotation: Any) -> bool:
    """PS-20: can a value decoded from this annotation enter a set?

    `Any` and the unparameterised forms answer yes here and are guarded at
    decode time instead, where the payload is what decides. A `dict`, a `list`
    or a dataclass answers no statically, so `set[dict[str, int]]` is refused
    as an annotation rather than surfacing as `unhashable type: 'dict'` leaked
    out of the set constructor and charged to the model.
    """
    if annotation is Any or annotation is None or annotation is type(None):
        return True
    origin = get_origin(annotation)
    if origin is Literal:
        return True
    if _is_union(origin):
        return all(_hashable_from_json(arm) for arm in get_args(annotation))
    if origin is None and isinstance(annotation, type):
        if annotation in _SCALARS:
            return True
        try:
            return issubclass(annotation, Enum)
        except TypeError:
            return False
    return False


def describe_type(return_type: Any) -> str:
    """Human-and-model readable contract for the declared return type.

    PS-20: the refusal is raised here as well as in the decoder, so a defect in
    an agent's own return annotation is found before a token is spent.

    PS-24: a field may declare what it is FOR, in its own field metadata, and
    that sentence is rendered beside the field. Measured: an obligation stated
    in the instruction is weaker than the same obligation stated at the point of
    the output contract, and a paragraph a thousand characters upstream lost to
    one sentence beside the field.

    The purpose is documentation and is enforced by nothing. PS-20's invariant
    -- nothing rendered that is not enforced -- is over TYPES, and does not
    reach here; a payload contradicting a purpose is still valid. The mechanism
    is `field(metadata=...)` rather than `Annotated` deliberately: `Annotated`
    is in PS-20's unsupported set, while metadata leaves the annotation itself
    untouched, so PS-19/PS-20/PS-21 walk the tree they always walked.
    """
    _ensure_supported(return_type)
    if is_dataclass(return_type) and isinstance(return_type, type):
        hints = get_type_hints(return_type)
        lines = [f"Return a JSON object of type `{return_type.__name__}` with fields:"]
        lines += [
            f"- `{f.name}`: {_type_name(hints.get(f.name, Any))}"
            f"{_purpose_suffix(f)}"
            for f in fields(return_type)
        ]
        return "\n".join(lines)
    return f"Return a JSON value of type `{_type_name(return_type)}`."


def _purpose_suffix(declared: Any) -> str:
    """PS-24: the declared purpose, or nothing at all.

    A field that declares none renders byte-for-byte as it did before this
    requirement existed, which is what makes the clause additive.
    """
    purpose = str(declared.metadata.get(PURPOSE, "")).strip()
    return f" — {purpose}" if purpose else ""


def _type_name(annotation: Any) -> str:
    """PS-19: render an annotation with every type parameter it declares.

    The previous body was `getattr(annotation, "__name__", None) or
    str(annotation)`. Every parameterised generic in Python carries a
    `__name__` equal to its bare origin, so the first branch always won and
    the parameters were discarded before `str()` was ever reached: the model
    was shown `tuple` for `tuple[str, ...]` and the bare word `Optional` for
    `Optional[X]`, while the same type spelled `X | None` rendered correctly
    only because `types.UnionType` has no `__name__`.

    Rendering is in JSON's vocabulary, not Python's -- `None` is `null` --
    because the thing being described is a JSON payload. PS-21 bounds this:
    a dataclass renders by name and is never expanded inline, so a
    self-referential annotation terminates.
    """
    if annotation is Any:
        return "Any"
    if annotation is None or annotation is type(None):
        return "null"
    if annotation is Ellipsis:
        return "..."
    origin = get_origin(annotation)
    if origin is None:
        # An Enum's contract is the values its members carry; the class name
        # names nothing the model can emit.
        if isinstance(annotation, type) and issubclass(annotation, Enum):
            return " | ".join(repr(member.value) for member in annotation)
        return getattr(annotation, "__name__", None) or str(annotation)
    if origin is Literal:
        return " | ".join(repr(arg) for arg in get_args(annotation))
    if _is_union(origin):
        return " | ".join(_type_name(arg) for arg in get_args(annotation))
    args = get_args(annotation)
    base = getattr(origin, "__name__", None) or str(origin)
    if not args:
        return base
    return f"{base}[{', '.join(_type_name(arg) for arg in args)}]"


def _json_block(value: Any) -> str:
    return "```json\n" + json.dumps(value, indent=2, default=_json_default) + "\n```"


def _json_default(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    return str(value)


def _is_union(origin: Any) -> bool:
    """Both spellings of one type: `Optional[X]`/`Union[X, Y]` and `X | Y`."""
    return origin is Union or origin is UnionType


def _coerce(value: Any, annotation: Any, path: str = "$") -> Any:
    """Decode JSON into the declared annotation, validating leaves (PS-15/PS-16).

    ``path`` accumulates the position of the value inside the payload so a
    rejection can name the field rather than the exception that leaked out of
    the loop. Raises ``TypeError``, never ``PiDecodeError`` directly, so
    ``decode_payload`` keeps wrapping it into the message PS-9 requires.
    """
    # KN-3: an unannotated generative method degrades to `Any` -- the compiler
    # substitutes it (agents/base.py), so `Any` is the absence of a contract.
    if annotation is Any:
        return value
    # PEP 484: `None` in an annotation means `NoneType`. Treating it as the
    # absence of a contract accepted every payload while `_type_name` rendered
    # it as `null` -- the PS-20 divergence, in the one annotation that spells
    # itself the same as "nothing declared".
    if annotation is None:
        annotation = type(None)
    origin = get_origin(annotation)
    # A bare `tuple`/`list` is still a sequence declaration, just one that
    # names no element type.
    if origin is tuple or annotation is tuple:
        return tuple(_coerce_sequence(value, annotation, path))
    if origin is list or annotation is list or origin in _SEQUENCE_ORIGINS:
        return _coerce_sequence(value, annotation, path)
    # PS-16: JSON has no set literal, so an array is the only payload a set
    # annotation can ever receive. The bare form previously rejected every
    # payload that exists and the parameterised form returned a `list`
    # wearing a `set` annotation -- both directions of the same divergence.
    if origin in (set, frozenset) or annotation in (set, frozenset):
        items = _coerce_sequence(value, annotation, path)
        try:
            return (origin or annotation)(items)
        except TypeError as exc:
            # An unparameterised `set` states no element contract, so the
            # payload is what decides. That is a model failure and owes the
            # PS-15 diagnostic, not `unhashable type: 'dict'` leaked out of a
            # constructor. A parameterised one cannot reach here: PS-20 refuses
            # an unhashable element annotation before decoding starts.
            raise TypeError(
                f"{path}: expected a set of hashable values matching "
                f"{_type_name(annotation)}, got an element that is not: {exc}"
            ) from None
    if origin is dict or annotation is dict:
        return _coerce_mapping(value, annotation, path)
    if _is_union(origin):
        return _coerce_union(value, annotation, path)
    if origin is Literal:
        return _coerce_literal(value, annotation, path)
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return _coerce_enum(value, annotation, path)
    if is_dataclass(annotation) and isinstance(annotation, type):
        if not isinstance(value, dict):
            # PS-15: this site named neither the path nor the received type,
            # so a nested contract given a string and one given a number
            # produced byte-identical diagnostics.
            raise TypeError(
                f"{path}: expected an object of type {annotation.__name__}, "
                f"got {type(value).__name__}"
            )
        hints = get_type_hints(annotation)
        known = {f.name for f in fields(annotation)}
        kwargs = {
            key: _coerce(item, hints.get(key, Any), f"{path}.{key}")
            for key, item in value.items()
            if key in known
        }
        return annotation(**kwargs)
    # PS-15: the leaf. Gated on `origin is None` deliberately -- on Python
    # 3.10 `isinstance(dict[str, int], type)` is True and `isinstance` against
    # a parameterised generic then raises, so an unguarded check here would
    # behave differently on the two interpreter legs CI runs.
    if origin is None and isinstance(annotation, type):
        return _coerce_leaf(value, annotation, path)
    # PS-20: unreachable, because `_ensure_supported` walked this same tree
    # before decoding began. It is a raise rather than a `return value` because
    # `return value` is exactly the hole that stood here -- `Callable`,
    # `Mapping`, `TypedDict`, `Annotated` and unresolved type variables passed
    # through unexamined while `_type_name` rendered them by `repr`.
    raise _unsupported(annotation, path)


def _coerce_sequence(value: Any, annotation: Any, path: str) -> list[Any]:
    """PS-16: a sequence is declared, so only a JSON array satisfies it.

    JSON arrays decode to `list` and to nothing else, so this single guard
    covers every way the old code silently produced a plausible sequence from
    something that was not one: a `str` shredded into one element per
    character, a JSON object yielding its keys and discarding its values, and
    a number leaking `'int' object is not iterable` out of the loop below.

    A fixed-length `tuple[X, Y]` is a different declaration from a variadic
    `tuple[X, ...]` and is decoded as one. Applying `args[0]` to every element
    made `tuple[str, int]` reject `["a", 1]` -- its own valid payload -- while
    checking no arity made it accept any number of elements.
    """
    args = get_args(annotation)
    if get_origin(annotation) is tuple and args and Ellipsis not in args:
        expected = _type_name(annotation)
        if not isinstance(value, list):
            raise TypeError(
                f"{path}: expected an array matching {expected}, "
                f"got {type(value).__name__}"
            )
        if len(value) != len(args):
            raise TypeError(
                f"{path}: expected {len(args)} elements for {expected}, "
                f"got {len(value)}"
            )
        return [
            _coerce(item, item_type, f"{path}[{index}]")
            for index, (item, item_type) in enumerate(zip(value, args, strict=True))
        ]
    item_type = args[0] if args else Any
    if not isinstance(value, list):
        raise TypeError(
            f"{path}: expected an array of {_type_name(item_type)}, "
            f"got {type(value).__name__}"
        )
    return [
        _coerce(item, item_type, f"{path}[{index}]")
        for index, item in enumerate(value)
    ]


def _coerce_mapping(value: Any, annotation: Any, path: str) -> dict[Any, Any]:
    """PS-15: `dict[K, V]` declares a key type and a value type, so both bind.

    JSON object keys are always strings, so `dict[int, str]` is a contract no
    payload can satisfy. The key is validated rather than assumed, and the
    resulting rejection is a property of JSON -- named in SPEC-0003's residual
    weaknesses so the diagnostic is not read as a model failure.
    """
    args = get_args(annotation)
    key_type, value_type = args if len(args) == 2 else (Any, Any)
    if not isinstance(value, dict):
        raise TypeError(
            f"{path}: expected an object of {_type_name(annotation)}, "
            f"got {type(value).__name__}"
        )
    return {
        _coerce(key, key_type, f"{path}.{key} (key)"): _coerce(
            item, value_type, f"{path}.{key}"
        )
        for key, item in value.items()
    }


def _coerce_union(value: Any, annotation: Any, path: str) -> Any:
    """PS-15: a union is a set of alternatives, all of them checked.

    Unions fell through to `return value`, so `str | None` accepted `12345`
    unexamined -- the exact permissiveness PS-15 was written to close, left
    open inside PS-15's own implementation.

    Two things beyond that, both of them PS-15's own complaint reappearing one
    level up. An arm the payload *already* satisfies wins before any arm that
    would convert it, because trying arms in declaration order let PS-15's
    float carve-out turn `2` into `2.0` under `float | int` when the `int` arm
    matched exactly. And when exactly one arm is structured -- a dataclass or a
    container, something with an inside -- its rejection is the union's
    rejection, because `$: expected Inner | null, got dict` discards which
    field failed and reports two different failures identically.
    """
    arms = get_args(annotation)
    for arm in arms:
        if arm in _SCALARS and type(value) is arm:
            return value
    failures: list[tuple[Any, Exception]] = []
    for arm in arms:
        if arm is type(None):
            if value is None:
                return None
            continue
        try:
            return _coerce(value, arm, path)
        except (TypeError, ValueError) as exc:
            failures.append((arm, exc))
    structured = [arm for arm in arms if _is_structured(arm)]
    if len(structured) == 1:
        for arm, exc in failures:
            if arm is structured[0]:
                raise exc
    raise TypeError(
        f"{path}: expected {_type_name(annotation)}, got {type(value).__name__}"
    )


def _is_structured(annotation: Any) -> bool:
    """PS-15: an arm with an inside, whose rejection has a leaf to point at."""
    if is_dataclass(annotation) and isinstance(annotation, type):
        return True
    origin = get_origin(annotation)
    return origin is not None and (
        origin in _BARE_CONTAINERS or origin in _SEQUENCE_ORIGINS
    )


def _coerce_literal(value: Any, annotation: Any, path: str) -> Any:
    """PS-15: a `Literal` admits its declared values and no others.

    Compared by type as well as equality, because `True == 1` in Python and a
    JSON boolean would otherwise satisfy `Literal[1]`.
    """
    for admissible in get_args(annotation):
        if type(value) is type(admissible) and value == admissible:
            return value
    raise TypeError(f"{path}: expected {_type_name(annotation)}, got {value!r}")


def _coerce_enum(value: Any, annotation: type, path: str) -> Any:
    """PS-15: an `Enum` field holds a member, so the payload carries its value.

    Returns the member, not the raw value: the annotation says the field holds
    a `Color`, and a caller is entitled by that annotation to assume so.

    Compared by type as well as equality, exactly as `_coerce_literal` and
    `_coerce_leaf` are, because `True == 1` and `hash(True) == hash(1)` in
    Python: `annotation(value)` resolves through a dict keyed by member value,
    so a payload of `true` would otherwise return the member whose value is 1.
    """
    for member in annotation:
        if type(value) is type(member.value) and value == member.value:
            return member
    raise TypeError(f"{path}: expected {_type_name(annotation)}, got {value!r}")


def _coerce_leaf(value: Any, annotation: type, path: str) -> Any:
    """PS-15: a scalar leaf must be the type the annotation declares.

    Python's own numeric relations get both carve-outs backwards, so both are
    explicit rather than trusted to `isinstance`.
    """
    # `isinstance(True, int)` is True, so a bare check accepts `true` for an
    # integer field. JSON has a distinct boolean; the contract does too.
    if annotation in (int, float) and isinstance(value, bool):
        raise TypeError(f"{path}: expected {annotation.__name__}, got bool")
    # `isinstance(1, float)` is False and JSON has one numeric type, so
    # without this the literal `2` fails a float field. PEP 484 says an int is
    # acceptable where a float is declared.
    if annotation is float and isinstance(value, int):
        return float(value)
    # The same argument runs the other way and was applied in one direction
    # only: `3.0` and `3` are the same number written twice, and a JSON writer
    # chooses between them freely. `3.5` remains a rejection -- what the
    # annotation constrains is the value, not its spelling.
    if annotation is int and isinstance(value, float) and value.is_integer():
        return int(value)
    if not isinstance(value, annotation):
        raise TypeError(
            f"{path}: expected {annotation.__name__}, got {type(value).__name__}"
        )
    return value
