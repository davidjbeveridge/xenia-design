# Run contract and handoff format

## Working artifacts

Keep these files when the environment permits:

- `design-artifacts/context.md`
- `design-artifacts/visual-design-run.json`
- `design-artifacts/directions.json`
- `design-artifacts/design-brief.json`
- `design-artifacts/renders/`
- `design-artifacts/critic/`
- `design-artifacts/audits/`
- `design-artifacts/design-gate.md`

Do not litter the product source tree with temporary screenshots. Remove artifacts unless they are useful evidence or the user asks to retain them.

## Final report template

```markdown
## Result
<what was designed or changed>

## Direction
<selected creative direction or existing-system constraints>

## Evidence
- States/viewports rendered: ...
- Functional path checked: ...
- Critic: <score or not run, with reason>
- Production gate: PASS / CONDITIONAL / FAIL

## Technique ledger
| Technique | Status | Evidence or rationale |
|---|---|---|
| External entropy | ... | ... |
| Ambitious direction | ... | ... |
| Fresh-context critic | ... | ... |
| Image enrichment | ... | ... |
| Motion/video enrichment | ... | ... |
| Subtraction | ... | ... |
| AI-tell removal | ... | ... |
| Copy rewrite | ... | ... |

## Remaining deviations
<none, or explicit items>
```

A code build is not rendered evidence. A critic score without the screenshot, brief, rubric, and iteration number is not auditable evidence.
