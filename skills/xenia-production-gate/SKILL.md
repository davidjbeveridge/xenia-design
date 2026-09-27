---
name: xenia-production-gate
description: Compiles functional, responsive, accessibility, visual-critique, subtraction, AI-tell, copy, and rendered-evidence results into a final design handoff gate. Use at the end of substantial visual work or directly to decide whether an implementation is ready. The bundled compiler produces PASS, CONDITIONAL, or FAIL from machine-readable evidence and explicit waivers; it does not let a successful build substitute for visual verification.
license: MIT
compatibility: Python 3.9+ for gate compilation. Accepts reports from the other suite skills or equivalent JSON evidence.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Production Design Gate

A build that compiles can still look unfinished. A beautiful screenshot can still be unusable. Gate both.

## Required evidence

For a substantial web design, collect:

1. Validated design brief or established-system constraints.
2. Functional checks for the primary workflow and important states.
3. Render manifest for every required state and viewport.
4. Runtime inspection from `xenia-web-proof`.
5. Latest fresh-context critic result, unless the route explicitly made critique unnecessary.
6. Subtraction ledger or explicit evidence that a subtraction pass occurred.
7. AI-tell audit.
8. Copy lint and visible-copy review.
9. Intentional deviations and waivers with owner and rationale.
10. For a showcase or frontier `signature_experience`, a first-proof record showing the defining moment, its evidence, and temporal proof when required.
11. For broad showcase/frontier experience work, a composition/craft and matched-variant review: pass `--experience-review <report.json> --require-experience-review`. Record protected-quality regressions and actual temporal/listening evidence when relevant. The compiler validates the report, not the truth of its aesthetic judgment or the files it cites.

For slides, reports, diagrams, native interfaces, and other non-web artifacts, replace browser evidence with native exports or renders at the actual delivery dimensions and pass `--no-require-inspect`. Preserve the same principles: objective checks first, visual judgment second, explicit exceptions last.

## Compile the gate

```bash
python scripts/gate_tool.py \
  --brief-validation .visual-proof/brief-validation.json \
  --inspect .visual-proof/inspect.json \
  --critic .visual-proof/critic.json \
  --ai-tells .visual-proof/ai-tells.json \
  --copy-lint .visual-proof/copy-lint.json \
  --functional .visual-proof/functional.json \
  --signature-proof .visual-proof/signature-proof.json \
  --require-signature-proof \
  --critic-threshold 9 \
  --out .visual-proof/design-gate.md \
  --json-out .visual-proof/design-gate.json
```

Use `--waivers waivers.json` only for conscious, documented exceptions. A waiver must identify an issue code, rationale, owner, and disposition. Do not use waivers to hide unknown state.

## Default blocking conditions

- Brief validation errors.
- Failed functional checks.
- Material horizontal overflow.
- Likely clipped required text.
- Missing accessible names on interactive controls.
- Missing `alt` attributes on rendered images.
- Reported text contrast below the configured threshold.
- Critic score below the required threshold.
- Any unresolved `critical` or `high` critic gap.
- Required critic or evidence missing.
- Required signature-experience proof missing, failed, or lacking required temporal evidence.
- Required experience review missing, unresolved, malformed, mismatched or reporting a protected-quality regression. Missing required listening/playback cannot be waived into a verified artistic claim.

AI-tell and copy-lint findings are warnings by default because they require context. They block only when promoted by the project policy, a critic gap, or `--strict`.

## Human visual gate

The compiled report does not replace direct comparison. Before handoff, inspect the latest renders and answer:

- Does the result match the design contract or existing system?
- Is the first priority obvious?
- Is the visual direction coherent rather than a collection of effects?
- Are type, spacing, alignment, imagery, iconography, and motion deliberate at every checked viewport?
- Does the product look complete in empty, loading, error, success, and destructive states that matter?
- Would a strong design team still leave obvious review comments?
- For a showcase contract, does the defining moment actually occur—or has it been replaced by a well-polished ordinary page?

If yes to the last question, fail the gate and fix them.

## Status meaning

- `PASS`: all required evidence exists, no blocking issue remains, and no unresolved warning needs owner action.
- `CONDITIONAL`: no blocker remains, but documented warnings or waivers require explicit acceptance.
- `FAIL`: at least one blocking issue remains or required evidence is missing.

## Handoff

Return the gate report, evidence locations, viewports/states checked, critic score, waived issues, intentional deviations, and the technique ledger. Do not say “pixel perfect” or “fully accessible” unless evidence supports those exact claims.

Read [references/gate-criteria.md](references/gate-criteria.md) for issue codes and waiver format.

## 3.1 stage-aware workflow verification

New director runs also pass `--workflow-record visual-design-run.json --require-workflow --project .`. The compiler validates Studio selection/delegation, explicit delivery stage, scoped feedback invalidation, actual-source hashes, inspected evidence, required checks, quality gaps and protected regressions, and asset rights/status. It does not infer these from prose or a successful build. Legacy callers without this flag retain their existing contract.

A concept can pass as a concept with labeled placeholders and replacement briefs; this does not produce a production PASS. Production blocks required placeholders, unknown rights, absent selection, stale/uninspected evidence, and unresolved serious defects. Workflow integrity failures cannot be waived into approval. Final reports include delivery stage and never imply publication. The no-required-inspect switch remains correct for non-web output, but real medium-native proof is still required.
