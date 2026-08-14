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
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, get_args, get_origin, get_type_hints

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


def describe_type(return_type: Any) -> str:
    """Human-and-model readable contract for the declared return type."""
    if is_dataclass(return_type) and isinstance(return_type, type):
        hints = get_type_hints(return_type)
        lines = [f"Return a JSON object of type `{return_type.__name__}` with fields:"]
        lines += [
            f"- `{f.name}`: {_type_name(hints.get(f.name, Any))}"
            for f in fields(return_type)
        ]
        return "\n".join(lines)
    return f"Return a JSON value of type `{_type_name(return_type)}`."


def _type_name(annotation: Any) -> str:
    return getattr(annotation, "__name__", None) or str(annotation)


def _json_block(value: Any) -> str:
    return "```json\n" + json.dumps(value, indent=2, default=_json_default) + "\n```"


def _json_default(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    return str(value)


def _coerce(value: Any, annotation: Any) -> Any:
    """Structural coercion of decoded JSON into the declared annotation."""
    if annotation is Any or annotation is None:
        return value
    origin = get_origin(annotation)
    if origin is tuple:
        args = get_args(annotation)
        item_type = args[0] if args else Any
        return tuple(_coerce(item, item_type) for item in value)
    if origin is list:
        args = get_args(annotation)
        item_type = args[0] if args else Any
        return [_coerce(item, item_type) for item in value]
    if is_dataclass(annotation) and isinstance(annotation, type):
        if not isinstance(value, dict):
            raise TypeError(f"expected an object for {annotation.__name__}")
        hints = get_type_hints(annotation)
        known = {f.name for f in fields(annotation)}
        kwargs = {
            key: _coerce(item, hints.get(key, Any))
            for key, item in value.items()
            if key in known
        }
        return annotation(**kwargs)
    return value
