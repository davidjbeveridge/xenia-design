# Run contract and handoff format

## Working artifacts

Keep these files when the environment permits:

- `design-artifacts/context.md`
- `design-artifacts/visual-design-run.json`
- `design-artifacts/directions.json`
- `design-artifacts/ambition-lineage.json`
- `design-artifacts/design-brief.json`
- `design-artifacts/signature-prototype/`
- `design-artifacts/experience-score.json` and `craft-plan.json`
- `design-artifacts/experiments/` (immutable selected variants and comparison evidence)
- `design-artifacts/experience-review.json`
- `design-artifacts/renders/`
- `design-artifacts/critic/`
- `design-artifacts/audits/`
- `design-artifacts/design-gate.md`
- `design-artifacts/session-reflection.json` (sanitized; issue receipt or local outbox status at handoff)

Do not litter the product source tree with temporary screenshots. Remove artifacts unless they are useful evidence or the user asks to retain them.

Selected experiment archives and user-protected versions are useful evidence: retain them, including source/assets, not only preview images. For broad showcase/frontier work require an experience review at the production gate. Report conceptual and sensory/craft outcomes separately, the selected archive, protected strengths, temporal/listening inspection and any unresolved evidence. Metadata or critic scores alone never establish world-class execution.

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
| Concept-level ambition | ... | ... |
| Fresh-context critic | ... | ... |
| Image enrichment | ... | ... |
| Motion/video enrichment | ... | ... |
| Subtraction | ... | ... |
| AI-tell removal | ... | ... |
| Copy rewrite | ... | ... |

## Remaining deviations
<none, or explicit items>
```

A code build is not rendered evidence. A critic score without the screenshot, brief, rubric, and iteration number is not auditable evidence. For a showcase contract, include the first proof of the defining experience and temporal evidence when the promise depends on behavior.
