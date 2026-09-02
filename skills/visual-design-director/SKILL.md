---
name: visual-design-director
description: Orchestrates end-to-end visual design for websites, apps, dashboards, desktop or mobile interfaces, slides, reports, diagrams, and visual prototypes. Use automatically when asked to design, redesign, restyle, modernize, polish, or substantially improve a visual artifact. It routes through creative divergence, an executable design brief, rendered critique, purposeful imagery or motion, subtraction, AI-tell cleanup, copy polish, and production verification without requiring the user to name each technique. Do not use the full workflow for a tiny isolated CSS adjustment unless broader visual judgment is requested.
license: MIT
compatibility: Agent Skills clients. Optional modules need Python, Node.js/Playwright, ffmpeg, screenshot access, image/video generation, or a fresh-context subagent.
metadata:
  suite: visual-design-skills
  version: "1.0.0"
  role: orchestrator
---

# Visual Design Director

Own the result. Do not make the user remember the component skills.

## Core contract

For every substantial visual task:

1. Classify the task and preserve hard constraints.
2. Consider all eight technique modules.
3. Load only the relevant sibling skill instructions when their stage begins.
4. Prefer deterministic scripts and direct tool calls over additional model loops.
5. Delegate medium-specific implementation to the repository's normal frontend, native-app, slides, document, or visualization skill when one exists; retain ownership of the design workflow and gate.
6. Use at most one bounded critic loop unless the user explicitly requests deeper exploration.
7. Verify rendered output, not merely code or source files.
8. Finish with a technique ledger and concrete evidence.

Read [references/routing.md](references/routing.md) before choosing the route. Read [references/run-contract.md](references/run-contract.md) before final handoff.

## Step 1: Establish reality

Inspect the supplied brief, files, repository, current render, existing design system, product behavior, audience, platform, content, accessibility requirements, and implementation constraints.

Do not invent product claims, customer proof, metrics, legal copy, navigation, workflows, or brand rules. Resolve what can be learned from the project before asking the user. When evidence is incomplete, make the smallest reversible assumption and state it in the final ledger.

Classify the scope:

- `greenfield`: no established visual system or the user invites invention.
- `broad-redesign`: current structure may change materially.
- `system-extension`: new work must fit an established design language.
- `polish`: structure is mostly correct; quality is not.
- `focused-fix`: a small, local visual issue.
- `critique-only`: assess without implementing.

## Step 2: Create a technique ledger immediately

Initialize the deterministic run record when a writable workspace is available:

```bash
python scripts/runbook.py init --scope greenfield --task-id '<id>' --summary '<task>' --out visual-design-run.json
```

Use the actual classified scope. Validate the completed ledger before handoff:

```bash
python scripts/runbook.py validate visual-design-run.json --final
```

Track these entries throughout the task:

| Technique | Skill | Status |
|---|---|---|
| External entropy / seed variety | `creative-seeds` | pending |
| Ambitious directions | `design-direction-explorer` | pending |
| Fresh-context critic | `visual-critic-loop` | pending |
| Image enrichment | `image-design-enrichment` | pending |
| Motion/video enrichment | `motion-design-enrichment` | pending |
| Subtraction | `design-subtraction` | pending |
| AI-tell removal | `ai-tell-audit` | pending |
| Deliberate copy rewrite | `visual-copy-polish` | pending |

Every entry must end `applied`, `skipped`, or `not-applicable`, with evidence or a reason. “Forgot” is not a valid outcome.

## Step 3: Route by scope

### Greenfield or broad redesign

1. Read `../creative-seeds/SKILL.md`; generate reproducible external entropy.
2. Read `../design-direction-explorer/SKILL.md`; create materially different directions. Do not generate minor palette variants of one layout.
3. Select the strongest direction against product fit, differentiation, usability, feasibility, and emotional target. In autopilot mode, select without blocking on approval and preserve alternatives in the work log.
4. Read `../design-brief-forge/SKILL.md`; create and validate the design contract before implementation.
5. Produce the concept or implementation in the target medium. When a specialized implementation skill exists, pass it the validated brief and exact constraints rather than duplicating its engineering workflow.
6. Capture rendered evidence. For web work, read `../web-visual-proof/SKILL.md`.
7. Read `../visual-critic-loop/SKILL.md`; run the bounded critic pass.
8. Consider image and motion enrichment separately. Apply only when they add specific value.
9. Run subtraction, AI-tell audit, and copy polish in that order.
10. Read `../production-design-gate/SKILL.md`; do not hand off before the gate passes or remaining blockers are explicit.

### System extension

1. Extract the existing system: spacing, typography, color roles, component anatomy, containers, imagery, motion, voice, interaction patterns, and accessibility behavior.
2. Suppress random divergence unless the user explicitly wants a new direction. Mark seed variety and ambitious directions `skipped: existing-system fidelity`.
3. Use `design-brief-forge` to record constraints and the few allowed signature moves.
4. Implement, render, critique, subtract, audit tells, polish copy, and run the production gate.
5. Penalize novelty that weakens consistency.

### Polish

Start from rendered evidence. Run `web-visual-proof` when applicable, then `visual-critic-loop`, `design-subtraction`, `ai-tell-audit`, `visual-copy-polish`, and `production-design-gate`. Consider image or motion enrichment but do not add assets merely to make the process feel complete.

### Focused fix

Make the smallest coherent change, render the affected state and one neighboring state, and run a focused production gate. Mark unrelated techniques `not-applicable: focused fix`.

### Critique only

Use rendered evidence and the critic rubric. Do not edit. Return ranked gaps, evidence, and a repair sequence. Run deterministic diagnostics first when possible.

## Step 4: Deterministic-first policy

Use this order whenever possible:

1. Existing repository commands, tests, and design tokens.
2. Deterministic suite scripts: random seeds, direction matrix, brief validation, source scans, copy lint, viewport capture, DOM/style inspection, video probing, and gate compilation.
3. Direct image or video generation tools for asset creation.
4. One fresh-context critic for aesthetic judgment.
5. Additional agent iterations only when the prior pass produced measurable improvement and a concrete unresolved gap remains.

Never ask a model to “be random.” Never spawn many ideation agents when a seeded direction matrix will do. Never ask a critic to inspect implementation code when the question is visual quality.

## Step 5: Bounded critique

Default maximum: two implementation/critique cycles after the first render, three only for showcase work.

Stop when either condition is met:

- The critic rates the result at least 9/10 against the explicit design contract and no high-severity gap remains.
- The latest cycle improved less than 0.25 points or repeats the same recommendation; report the unresolved tradeoff instead of burning tokens.

The critic never decides product truth, legal correctness, or whether invented copy is acceptable.

## Step 6: Enrichment discipline

Images and generated motion are optional outcomes, mandatory considerations.

Apply image enrichment when a specific visual asset materially improves comprehension, brand memory, atmosphere, or product tangibility. Apply generated video only when complex physical/material motion or keyframe interpolation creates value that ordinary code animation cannot produce efficiently.

Prefer code-native controls, text, charts, and state transitions. Respect reduced motion. Do not ship generated media that obscures content, degrades load time, or becomes the interface itself.

## Step 7: Polish order

Always polish in this order:

1. Remove structural clutter and redundant containers.
2. Remove ornamental clutter and weak effects.
3. Remove stereotyped AI patterns while preserving intentional choices.
4. Rewrite visible copy from product facts and user intent.
5. Rebalance spacing, hierarchy, typography, color, imagery, and motion after deletion.
6. Re-render all relevant states and viewports.

## Final output

Use the format in [references/run-contract.md](references/run-contract.md). The final report must include:

- What changed and why.
- The selected design direction or system constraints.
- Rendered evidence and viewports/states checked.
- Critic score and top resolved gaps, if a critic ran.
- Production-gate result.
- The eight-entry technique ledger.
- Remaining intentional deviations or blockers.
