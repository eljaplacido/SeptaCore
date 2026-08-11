<!-- Conventional Commit subject, e.g. feat(repomap): inject deterministic map -->

## What changed

<!-- One paragraph. Lead with the outcome. -->

## Article III trail

- **Spec:** SPEC-NNNN (requirement ids: )
- **ADR:** <!-- if this changed an architectural decision, else "n/a" -->
- **Bead:** septa-NN

## Iron Rail evidence

- **RED:** <!-- the failing assertion and why it was the expected reason -->
- **GREEN:** <!-- paste the final line of `python scripts/check.py` -->

## Checklist

- [ ] A confirmed red state preceded the implementation
- [ ] No test was weakened, skipped, or deleted to reach green
- [ ] Every new EARS id is referenced by a test (traceability stage passes)
- [ ] `llms.txt` regenerated if modules or specs changed
- [ ] Under ~400 changed lines, or split with a reason stated above
