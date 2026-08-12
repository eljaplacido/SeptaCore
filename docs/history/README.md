# History

Working material from the project's first days. It is kept because the
specifications and ADRs cite it, and because this repository's habit is to
leave the evidence where it can embarrass the design rather than to tidy it
away. None of it is maintained, and none of it should be read as current.

**For what is true now**, read [`../../README.md`](../../README.md),
[`../../ARCHITECTURE.md`](../../ARCHITECTURE.md) and `../../specs/`.

| File | What it is |
| :--- | :--- |
| `Agentic Development Harness Blueprint.md` | The original design document the project was built from — the source of the "seven planes" framing. Kept **unedited**, including the parts later measurement contradicted: ADR-0005 cancelled four of its capabilities on evidence, and its 89.5% routing figure is unsourced and contradicted by a measured 61.2%. Cited by ADR-0004 and ADR-0005. |
| `EXTERNAL-REVIEW-2026-08-11.md` | An outside review of the blueprint, commissioned early. Useful as a record of what the design looked like to a stranger. Note that it repeats the blueprint's unsourced figures back as strengths, which is itself the finding ADR-0005 draws from it. Contains an expired AWS pre-signed URL — see [`../../SECURITY.md`](../../SECURITY.md). |
| `antifragile.md.md` | Research notes on antifragility that fed ADR-0007 and Article IX. The doubled extension is an artefact of how it was exported. |
| `cursor_septacore_development_harness.md` | A raw editor transcript from the first day. Never curated; kept only because it is the primary record of decisions the ADRs summarise. |

Two caveats worth stating, because this material is easy to misread:

- **Figures here are not evidence.** Several numbers in the blueprint and the
  review were later found to be unsourced or wrong. Where a measurement
  matters, the ADR that cites it is the authority, not the document it came
  from.
- **These are not specifications.** Only `specs/` defines behaviour, and only
  the gate decides whether the behaviour holds.
