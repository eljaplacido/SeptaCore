# specs/ — Living Specifications (Plane 1)

The immutable source of truth for all downstream agent activity.
Implementation is a *regenerable artifact* derived from these files —
never the other way around.

## Structure

- `specs/*.md` — functional and non-functional requirements, written in
  EARS (Easy Approach to Requirements Syntax).
- `specs/adr/` — Architecture Decision Records, numbered `NNNN-slug.md`.

## EARS quick reference

| Pattern | Template |
| :--- | :--- |
| Ubiquitous | The `<system>` shall `<response>`. |
| Event-driven | **When** `<trigger>`, the `<system>` shall `<response>`. |
| State-driven | **While** `<state>`, the `<system>` shall `<response>`. |
| Unwanted behavior | **If** `<condition>`, **then** the `<system>` shall `<response>`. |
| Optional | **Where** `<feature>`, the `<system>` shall `<response>`. |

## Change protocol (constitutionally mandated)

When systemic behavior must change, in this exact order:

1. Update the specification and corresponding ADR **first**.
2. Regenerate the task plan (beads in `.beads/issues.jsonl`) **second**.
3. Alter functional code **third**, via the TDD Iron Rail.
