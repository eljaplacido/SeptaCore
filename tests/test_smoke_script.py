"""Executable form of SPEC-0005 MC-7 (specs/0005-model-configuration.md).

MC-7 was reported "verified" by the traceability gate while no test asserted
it: the identifier matched only the prose range "MC-1 .. MC-7" inside a
docstring. Bead: septa-27.

`scripts/` is not a package, so the script is loaded by path rather than
imported by name.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SMOKE_PATH = REPO_ROOT / "scripts" / "smoke_pi.py"


def load_smoke() -> ModuleType:
    spec = importlib.util.spec_from_file_location("smoke_pi", SMOKE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestSmokeScriptConfiguration:
    def test_mc7_resolves_provider_and_model_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("SEPTACORE_PROVIDER", "gx10")
        monkeypatch.setenv("SEPTACORE_MODEL", "qwen3-coder")
        config = load_smoke().build_strategy(None, None).config
        assert config.provider == "gx10"
        assert config.model == "qwen3-coder"

    def test_mc7_explicit_arguments_win_over_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("SEPTACORE_PROVIDER", "gx10")
        monkeypatch.setenv("SEPTACORE_MODEL", "qwen3-coder")
        config = load_smoke().build_strategy("openrouter", "sonnet").config
        assert config.provider == "openrouter"
        assert config.model == "sonnet"

    def test_mc7_falls_back_to_the_specified_defaults(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("SEPTACORE_PROVIDER", raising=False)
        monkeypatch.delenv("SEPTACORE_MODEL", raising=False)
        config = load_smoke().build_strategy(None, None).config
        assert config.provider == "opencode-go"
        assert config.model == "deepseek-v4-pro"

    def test_mc7_no_provider_or_model_is_hardcoded_in_the_script(self) -> None:
        """The literal defect MC-7 was written against: the script used to
        name a provider directly rather than resolving one."""
        source = SMOKE_PATH.read_text(encoding="utf-8")
        body = "\n".join(
            line for line in source.splitlines() if not line.strip().startswith("#")
        )
        _, _, after_docstring = body.partition('"""')
        _, _, code = after_docstring.partition('"""')
        for hardcoded in ("openrouter", "anthropic", "haiku", "deepseek-v4-pro", "opencode-go"):
            assert hardcoded not in code, f"{hardcoded!r} is hardcoded in smoke_pi.py"
