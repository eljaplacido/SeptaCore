"""Executable form of SPEC-0005 (specs/0005-model-configuration.md).

Each test names the EARS requirement it encodes (MC-1 .. MC-7).
Bead: septa-12.
"""

from __future__ import annotations

import pytest

from septacore.strategies import (
    DEFAULT_MODEL,
    DEFAULT_PROVIDER,
    MissingCredentialError,
    require_credentials,
    resolve_model_config,
)


class TestResolution:
    def test_mc1_defaults_are_opencode_go(self) -> None:
        assert (DEFAULT_PROVIDER, DEFAULT_MODEL) == ("opencode-go", "deepseek-v4-pro")
        config = resolve_model_config(env={})
        assert config.provider == "opencode-go"
        assert config.model == "deepseek-v4-pro"

    def test_mc2_environment_overrides_defaults(self) -> None:
        config = resolve_model_config(
            env={"SEPTACORE_PROVIDER": "openrouter", "SEPTACORE_MODEL": "x/y"}
        )
        assert (config.provider, config.model) == ("openrouter", "x/y")

    def test_mc2_explicit_argument_wins_over_environment(self) -> None:
        config = resolve_model_config(
            provider="gx10",
            model="qwen3-coder",
            env={"SEPTACORE_PROVIDER": "openrouter", "SEPTACORE_MODEL": "x/y"},
        )
        assert (config.provider, config.model) == ("gx10", "qwen3-coder")

    def test_mc2_provider_and_model_resolve_independently(self) -> None:
        config = resolve_model_config(provider="openrouter", env={"SEPTACORE_MODEL": "x/y"})
        assert (config.provider, config.model) == ("openrouter", "x/y")


class TestCredentialPreflight:
    def test_mc4_missing_credential_names_provider_and_variable(self) -> None:
        with pytest.raises(MissingCredentialError) as excinfo:
            require_credentials("opencode-go", env={})
        message = str(excinfo.value)
        assert "opencode-go" in message
        assert "OPENCODE_API_KEY" in message

    def test_mc3_any_accepted_variable_satisfies_the_check(self) -> None:
        require_credentials("anthropic", env={"ANTHROPIC_OAUTH_TOKEN": "t"})
        require_credentials("anthropic", env={"ANTHROPIC_API_KEY": "k"})
        with pytest.raises(MissingCredentialError):
            require_credentials("anthropic", env={})

    def test_mc4_empty_string_is_not_a_credential(self) -> None:
        with pytest.raises(MissingCredentialError):
            require_credentials("openrouter", env={"OPENROUTER_API_KEY": ""})

    def test_mc5_oauth_and_custom_providers_are_exempt(self) -> None:
        """The harness cannot know how these authenticate, so it must not guess."""
        require_credentials("github-copilot", env={})
        require_credentials("gx10", env={})
