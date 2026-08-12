# USER.md — Operator Profile (max 2000 chars, enforced by gate)

- Environment: Windows 11, PowerShell 5 (no `&&` chaining, no heredocs),
  Python 3.13 in `.venv`. Repository: C:\Users\35845\SeptaCore.
- Never write source files with PowerShell `Set-Content`/`Out-File`: they
  emit a UTF-8 BOM, which makes `ast.parse` fail. That silently degrades a
  module's repo-map entry to "unparseable module" and now fails the
  traceability gate (TR-7). Use an editor, or Python with `encoding="utf-8"`.
- Local Python is 3.13, but `requires-python` is >=3.10 and CI runs 3.10.
  3.13 strips docstring indentation at compile time, so behaviour that looks
  like dead code here can be load-bearing there.
- Remote: https://github.com/eljaplacido/SeptaCore (gh CLI authenticated).
- Providers: subscription and local, not per-token APIs. Default is
  `opencode-go`/`deepseek-v4-pro`; override with `SEPTACORE_PROVIDER`/`SEPTACORE_MODEL`
  (SPEC-0005). Local GX10 box registers as a custom provider with a `baseUrl`
  in `~/.pi/agent/models.json`.
- Working style: build the harness progressively, strictly by blueprint
  maturity level; no speculative infrastructure ahead of measured need.
- Reporting: lead with the outcome, concise complete sentences, show real
  gate output rather than claims.
- Commits: imperative subject referencing the spec or bead id; body states
  the Article III trail (spec -> beads -> RED -> GREEN).
