# .pi/skills/ — Project-Level Open Agent Skills

This directory holds **project-level skill overrides** for the Pi terminal
agent. It is the highest-precedence tier in the skill discovery hierarchy:

    built-in skills → user-level skills → .pi/skills/ (this directory, wins)

## Skill anatomy

Each skill lives in its own directory containing a `SKILL.md` manifest with
YAML frontmatter, plus any supporting reference material or scripts:

    .pi/skills/
      tdd-loop/
        SKILL.md          # manifest: frontmatter + instructions
        references/       # optional supporting docs
        scripts/          # optional deterministic helper scripts

## Manifest template

```markdown
---
name: tdd-loop
description: Enforce the TDD Iron Rail - author a failing test, prove red, implement, prove green, then refactor.
---

# Instructions

1. Read the target requirement in specs/ and locate the bead in .beads/issues.jsonl.
2. Author a failing test under tests/. Run `python scripts/check.py` and confirm RED.
3. Implement the minimum code to pass. Run checks again and confirm GREEN.
4. Refactor only under green. Never weaken or delete a test to reach green.
```

## Rules

- Skills are invoked by implicit lifecycle mapping (design → spec skills,
  build → TDD skills, verify → review skills), not manual commands.
- Skills MUST NOT bypass the constitution in `AGENTS.md`. When a skill and
  the constitution conflict, the constitution wins.
- At Level 0/1, keep skills few and procedural. Skill promotion gates
  (Plane 7) arrive at Level 4 — do not build them now.
