# USER.md — Operator Profile (max 2000 chars, enforced by gate)

- Environment: Windows 11, PowerShell 5 (no `&&` chaining, no heredocs),
  Python 3.13 in `.venv`. Repository: C:\Users\35845\SeptaCore.
- Remote: https://github.com/eljaplacido/SeptaCore (gh CLI authenticated).
- Providers: subscription and local, not per-token APIs. Default is
  `opencode-go`/`glm-5`; override with `SEPTACORE_PROVIDER`/`SEPTACORE_MODEL`
  (SPEC-0005). Local GX10 box registers as a custom provider with a `baseUrl`
  in `~/.pi/agent/models.json`.
- Working style: build the harness progressively, strictly by blueprint
  maturity level; no speculative infrastructure ahead of measured need.
- Reporting: lead with the outcome, concise complete sentences, show real
  gate output rather than claims.
- Commits: imperative subject referencing the spec or bead id; body states
  the Article III trail (spec -> beads -> RED -> GREEN).
