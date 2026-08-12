# SPEC-0005: Provider and Model Configuration

- **Status:** Active
- **Date:** 2026-08-11
- **Beads:** septa-12, septa-90
- **Traces to:** SPEC-0003 (PiStrategy), ADR-0001 (shell and provider are
  interchangeable; intelligence lives in repository files)

## Motivation

`PiStrategy` hardcoded `provider="anthropic"`, `model="haiku"` and the smoke
script hardcoded OpenRouter. The operator runs subscription providers
(OpenCode Go, GitHub Copilot) and a local GX10 box, so provider choice is
deployment configuration, not source code.

A second problem is diagnosis: an unset credential currently surfaces as
Pi's own opaque failure late in the call. Configuration should fail before
the subprocess starts, naming the exact environment variable.

## Decision

The default is **`opencode-go` / `deepseek-v4-pro`**: a subscription provider
with reasoning-capable models and a 200K context, usable unattended with a
single API key (unlike Copilot's interactive OAuth). The model within the
provider is evidence-based (ADR-0005, Decision 3): in the measured six-model
screen at a 900s deadline, `deepseek-v4-pro` matched `glm-5.2` accuracy
(11/12) at half the shadow cost ($0.5956 vs $1.1668), and the `glm-5.2`
route stalled the full 300s returning 0 tokens on 2 of 2 recorded runs.

## Requirements (EARS)

- **MC-1 (Ubiquitous):** The default provider shall be `opencode-go` and the
  default model `deepseek-v4-pro`.
- **MC-2 (Ubiquitous):** Configuration shall resolve in strict precedence:
  an explicit argument, then `SEPTACORE_PROVIDER` / `SEPTACORE_MODEL`, then
  the defaults.
- **MC-3 (Ubiquitous):** Each known provider shall map to the credential
  environment variables Pi reads for it, accepting any one of them.
- **MC-4 (Unwanted):** If none of the resolved provider's credential
  variables is set, then the strategy shall raise `MissingCredentialError`
  naming the provider and the variables, before launching any subprocess.
- **MC-5 (State-driven):** While a provider is absent from the credential
  map — OAuth providers such as `github-copilot`, and custom local providers
  such as a GX10 entry in `models.json` — no credential check shall apply,
  because the harness cannot know how that provider authenticates.
- **MC-6 (Ubiquitous):** The environment shall be an injected field, never
  read from a global at call time, so configuration is testable state
  (AGENTS.md, Article II rule 1).
- **MC-7 (Ubiquitous):** `scripts/smoke_pi.py` shall use the resolved
  configuration rather than hardcoded provider or model values.
