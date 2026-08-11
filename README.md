# SeptaCore

**A repository-native harness that turns a specification into merged, verified
code — and refuses to claim a result it did not measure.**

Governance lives in version-controlled files, so any agent shell drives it:
Pi, Claude Code, Cursor, OpenCode. One command means green.

```powershell
pipx install --editable C:\path\to\SeptaCore

septacore ready                 # dependency-aware work, highest priority first
septacore claim septa-19        # take it
septacore check                 # lint · memory · map · traceability · skills · tests
septacore close septa-19
```

| | |
| :--- | :--- |
| Maturity | **Level 0/1** (Minimum Viable Harness) — [ADR-0001](specs/adr/0001-adopt-level-1-mvh.md) |
| Size | 1,726 LOC source · 2,153 LOC tests · **165 tests** |
| Specification | 10 specs · **86 EARS requirements, every one bound to a test** · 7 ADRs |
| Gate | 6 stages, identical locally and in CI (3.10 + 3.13) |
| Delivery | 21 PRs, protected `master`, squash-only, all green |

---

## The pipeline

Governance is a property of this line, not the product. The line is the product.

```mermaid
flowchart LR
  I[intent] --> S[EARS spec<br/>specs/]
  S --> A[decision<br/>specs/adr/]
  A --> B[bead<br/>.beads/issues.jsonl]
  B --> P[TaskPlan<br/>+ declared unknowns]
  P --> R[RED<br/>failing test]
  R --> G[GREEN<br/>minimum code]
  G --> C{{septacore check<br/>6 stages}}
  C -->|red| R
  C -->|green| D[PR → squash → protected master]
  D -.defect found.-> S
```

That dotted line is **Article IX**: a defect that reached a green gate is a
*specification* failure before a code failure, so it returns as a requirement
and a test — never as a patch alone.

## The seven planes

```mermaid
flowchart TB
  subgraph active["Built and enforced"]
    P1[Plane 1 · Specification<br/>constitution · EARS · ADRs · beads]
    P2[Plane 2 · Execution<br/>typed NOOA kernel · skills]
    P3[Plane 3 · Memory L1<br/>capped+floored manifests · generated map]
    P6[Plane 6 · Evaluation<br/>ONE gate · 6 stages · NOT MEASURED]
  end
  subgraph absent["Not built"]
    P4[Plane 4 · Routing<br/>REJECTED on evidence]
    P5a[Plane 5 · Transport<br/>measured ~1% gain]
    P5b[Plane 5 · Trust/policy<br/>no seam yet]
    P7[Plane 7 · Refinement<br/>doubly blocked]
  end
  P1 --> P2 --> P6
  P3 --> P2
  P6 -.Article IX.-> P1
  P5b -.needs a decision point.-> P2
```

| Plane | Status | What exists |
| :--- | :--- | :--- |
| **1 Specification** | **Built** | 10 articles, 86 EARS requirements, 7 ADRs, dependency-aware bead ledger |
| **1 · front half** | Adopting | Intake and the intent→waves compiler ([ADR-0006](specs/adr/0006-single-repo-scope-and-extensions.md)) |
| **2 Execution** | Partial | Typed kernel ([SPEC-0009](specs/0009-nooa-kernel.md)), one agent, one inference seam, 3 skills with an integrity gate |
| **3 Memory L1** | **Built** | Manifests capped *and* floored; map regenerated and compared |
| **3 Memory L2** | Seam broken | `history/` is gitignored, so nothing episodic survives a clone |
| **4 Routing** | **Rejected on evidence** | Measured 61.2% vs a 44.9% baseline |
| **5 Transport** | Not justified | Compression measured 0.9–1.4% compressible |
| **5 Trust/policy** | **No seam** | No call site asks "is this permitted" |
| **6 Evaluation** | **Built** | 6 stages; the gate tests itself; zero denominator = NOT MEASURED |
| **7 Refinement** | Absent | Presupposes 3-L2 and 5-policy |

## Adapting to maturity

The harness is meant to give a **different, smaller, correct answer** for a
small project than a large one — not to impose the same structure on both.

| Level | Trigger | Planes in play |
| :--- | :--- | :--- |
| **0 Scratch** | throwaway | constitution + formatter |
| **1 Solo** | persistent lifecycle | **1, 2, 3-L1, 6** — where this repo sits |
| **1.5 Portable** | governing a second repo | + relocatable tools, declared gate steps |
| **2 Growing** | measured context rot | + 3-L2 episodic ledger |
| **3 Production** | shared ownership, agent write credentials | + mutation gate, policy gateway |
| **4 Autonomous** | long-horizon parallel work | + 7 |

Promotion is **evidence-gated**: a level activates on measured friction and is
removed on measured absence of benefit. Four capabilities have been cancelled
this way; one added.

### Use cases

- **Greenfield** — intake → spec → beads → the Iron Rail from commit one.
- **Rescuing a scattered project** — the gate *wraps* an existing verify
  command rather than replacing it (needs SPEC-0012, see below).
- **Multi-repo** — one install governs many; `--repo` selects the target and
  the governed root is printed before anything runs.
- **Multi-shell** — Pi, Claude Code, Cursor and OpenCode read one constitution
  through thin pointers that deliberately restate nothing.

## What was measured

Every number here is reproducible in this repository or in a sibling one.

| Finding | Measurement | Consequence |
| :--- | :--- | :--- |
| Test suites lie about strength | **24.5%** mutation score behind a gate reporting 90 tests green, 55/55 requirements verified | 8 confirmed gaps closed; assertion strength became a property |
| Cynefin **model** routing | **61.2%** vs a 44.9% three-tier baseline; Chaotic recall **0%** | Plane 4 rejected, not deferred ([ADR-0005](specs/adr/0005-evidence-from-centralbrain.md)) |
| Context compression | **0.9–1.4%** compressible share (n=93) | Rust pre-commitment withdrawn |
| Unattended execution | Hung **9 minutes, zero bytes**; **48s** after the fix | Pi blocks on open stdin (PS-14) |
| Gate honesty | 3 of 6 stages printed GREEN over an empty tree | Zero denominator = NOT MEASURED (GT-6) |

## Honest limitations

Read this section before forming expectations.

**Unproven.** No benchmark result supports any performance claim. SeptaCore has
never been measured on SWE-bench, Terminal-Bench, or any public suite, and the
hypothesis that TDD-plus-mutation rails beat a standard harness on long-horizon
tasks is **untested here**. Claims elsewhere that this architecture yields large
token savings or routing gains are contradicted by the two measurements above.

**Not yet portable in practice.** The gate runs six Python-shaped stages. On a
TypeScript, Terraform or Godot project it honestly reports NOT MEASURED — which
is correct behaviour and not yet *useful* behaviour. [SPEC-0012](specs/0011-portable-operation.md)
(declared gate steps, with per-step `cwd` and a could-not-measure exit state) is
the missing piece, and until it lands the harness cannot wrap an incumbent gate.

**No `septacore init`.** Adopting the harness into an existing project is
currently manual.

**Known inconsistencies.**

- 29 mutation survivors reported but never individually verified.
- Articles I, VI and VIII are enforced by discipline, not mechanism. Article V
  gained push protection; the rest have not.
- Required approvals are **0** — GitHub forbids self-approval and this is a
  solo project, so a PR is compulsory and green but not independently reviewed.
- The Level 2 memory seam is declared and does not hold: `history/` is
  gitignored, so a clone inherits no decision history.
- Extensions (`agentlab`, observability, isolated-run execution) are named and
  triggered but not yet pluggable.

**Measured against a repository that is also its own subject.** Most validation
so far comes from SeptaCore governing SeptaCore. Dogfooding against unrelated
projects has already found defects invisible from the inside — including a gate
that verified *itself* and reported green about a tree it never opened.

## Documentation

| | |
| :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | The constitution — authoritative for every agent, in every shell |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Live plane status; supersedes the blueprint where they disagree |
| [`llms.txt`](llms.txt) | Generated repository map, injected into every model call |
| [`specs/`](specs/) | EARS requirements; [`specs/adr/`](specs/adr/) decisions |
| [Blueprint](Agentic%20Development%20Harness%20Blueprint.md) | Original aspiration, kept unedited with contradictions annotated |

## The one rule that matters

No implementation code before a confirmed failing test. Read `AGENTS.md` before
anything else — human or agent.
