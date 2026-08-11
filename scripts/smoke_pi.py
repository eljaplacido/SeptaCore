"""Live end-to-end smoke test of PiStrategy against a real provider.

Deliberately NOT part of scripts/check.py: the gate must stay deterministic,
offline, and free (SPEC-0003, PS-10). Run this by hand when you want to
confirm the harness can actually reach a model.

Provider and model resolve per SPEC-0005: an explicit flag, then
SEPTACORE_PROVIDER / SEPTACORE_MODEL, then the opencode-go default.

Usage:
    python scripts/smoke_pi.py [--provider NAME] [--model PATTERN]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from septacore.agents.triage import TriageAgent
from septacore.beads import Bead
from septacore.memory import CoreMemory
from septacore.repomap import RepoMap
from septacore.strategies import (
    MissingCredentialError,
    PiInvocationError,
    PiStrategy,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_strategy(provider: str | None, model: str | None) -> PiStrategy:
    """MC-7: the smoke script resolves configuration like any other caller.

    Extracted so the resolution path is testable without reaching a model;
    `main()` is a live network call and can never run inside the gate.
    """
    return PiStrategy(repo_root=REPO_ROOT, provider=provider, model=model)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default=None)
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    strategy = build_strategy(args.provider, args.model)
    agent = TriageAgent(
        repo_root=REPO_ROOT,
        strategy=strategy,
        core_memory=CoreMemory(root=REPO_ROOT),
        repo_map=RepoMap(root=REPO_ROOT),
    )

    ready = agent.ready_issues()
    bead = ready[0] if ready else Bead(
        id="smoke-1", type="task", title="Add a CONTRIBUTING.md quickstart"
    )
    config = strategy.config
    print(f"[smoke] planning {bead.id}: {bead.title}")
    print(f"[smoke] provider={config.provider} model={config.model}\n")

    try:
        plan = agent.plan_task(bead)
    except MissingCredentialError as exc:
        print(f"[smoke] NOT CONFIGURED: {exc}")
        return 2
    except PiInvocationError as exc:
        print(f"[smoke] FAILED to reach the model: {exc}")
        return 1

    print(f"bead_id           : {plan.bead_id}")
    print(f"failing_test_path : {plan.failing_test_path}")
    print(f"rationale         : {plan.rationale}")
    print("steps:")
    for index, step in enumerate(plan.steps, start=1):
        print(f"  {index}. {step}")

    # Article X: declared uncertainty is surfaced, not buried in the object.
    # An empty list is itself a claim - that nothing was assumed - so it is
    # reported rather than silently omitted.
    print()
    if plan.open_questions:
        print(f"open questions ({len(plan.open_questions)}) - answer these before executing:")
        for index, question in enumerate(plan.open_questions, start=1):
            print(f"  {index}. {question}")
    else:
        print("open questions: none declared (the plan asserts it assumed nothing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
