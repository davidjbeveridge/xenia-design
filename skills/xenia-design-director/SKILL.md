---
name: xenia-design-director
description: Orchestrates end-to-end visual design for websites, apps, dashboards, desktop or mobile interfaces, slides, reports, diagrams, and visual prototypes. Use automatically when asked to design, redesign, restyle, modernize, polish, or substantially improve a visual artifact. It routes through creative divergence, an executable design brief, rendered critique, purposeful imagery or motion, subtraction, AI-tell cleanup, copy polish, and production verification without requiring the user to name each technique. Do not use the full workflow for a tiny isolated CSS adjustment unless broader visual judgment is requested.
license: MIT
compatibility: Agent Skills clients. Optional modules need Python, Node.js/Playwright, ffmpeg, screenshot access, media provider capabilities, or a fresh-context subagent.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: orchestrator
---

# Xenia Design Director

Own the result. Do not make the user remember the component skills.

Xenia is the user-facing director persona; `xenia-design-director` remains the portable skill identifier. Extraordinary execution is a target, never a quality claim established by a prompt or passing script.

For bounded deterministic execution, model request/accept receipts, scoped preference editing and session reflection, see [the experimental runtime guide](references/runtime.md). Use its registered actions where they cover the task; preserve the existing runbook and medium-specific quality gates for coverage it does not yet provide. Runtime infrastructure passing tests is not creative-quality or local-model parity evidence.

## Lifecycle routing comes first

Choose one lifecycle route before choosing a creative scope. Do not run the entire artifact technique ledger for a setup-only request.

| User intent | Route and owner |
|---|---|
| Configure tools, providers, or start/adopt a project | **Set up**: read `../xenia-project-setup/SKILL.md`; inspect first, ask only consequential missing decisions, save scoped preferences and a draft project contract. |
| Produce an individual artifact | **Create**: use the creative scopes below with the strongest relevant shared tools. Do not require a durable identity package. |
| Establish a reusable cross-media identity | **Systemize**: read `../xenia-multimodal-system/SKILL.md`; preserve its package, approval and per-medium release contracts. |
| Produce new work within an existing identity | **Extend**: read the project's `VISUAL_DESIGN_SYSTEM.md` (or recorded custom entrypoint) and approved artifact playbook first; use canonical assets and shared tools without reinventing the identity. |
| Diagnose or maintain setup, templates, or providers | **Check/repair**: read `../xenia-project-setup/SKILL.md`; checks are read-only, repairs preview changes and preserve customization. |

Creation of a durable system is optional; use of an existing in-scope system is automatic. Inspect `DESIGN_PROJECT.md` and `.visual-design/project.json` when present, then follow their canonical references. Flag contradictions rather than silently choosing between competing systems. Product UX/component systems remain separate authorities; a collateral identity does not redefine application behavior.

Prefer capable tools, not maximal process. Budget comes from task intent. Before adopting or materially changing a durable brand direction, obtain explicit selection unless the user has specifically delegated that decision. Autopilot artifact design does not grant brand, spending, publication or account permissions.

## Core contract

For every substantial visual task:

1. Classify the task and preserve hard constraints.
2. Consider all technique modules and relevant media capabilities.
3. Load only the relevant sibling skill instructions when their stage begins.
4. Prefer deterministic scripts and direct tool calls over additional model loops.
5. Delegate medium-specific implementation to the repository's normal frontend, native-app, slides, document, or visualization skill when one exists; retain ownership of the design workflow and gate.
6. Use at most one bounded critic loop unless the user explicitly requests deeper exploration.
7. Verify rendered output, not merely code or source files.
8. Finish with a technique ledger and concrete evidence.

Read [references/routing.md](references/routing.md) before choosing the route. Read [references/run-contract.md](references/run-contract.md) before final handoff.

## Step 1: Establish reality

Inspect the supplied brief, files, repository, current render, existing design system, product behavior, audience, platform, content, accessibility requirements, and implementation constraints.

Before the first media generation, including concept studies and prototypes, read `../xenia-media-router/SKILL.md`. Retrieve per-medium preferences, distinguish the selected service from the interface exposing it, and verify capability, account access and cost. A blocked preference is not dispatchable; a saved preference is not proof of readiness. Discover built-in skills, MCPs, CLIs, local tools and browser services generically, without hardcoding this user's configuration. Read `../xenia-music-enrichment/SKILL.md` when music is relevant. Record music's applied/skipped decision and any media outputs, provider/interface, prompt lineage and verification in the run evidence.

Do not invent product claims, customer proof, metrics, legal copy, navigation, workflows, or brand rules. Resolve what can be learned from the project before asking the user. When evidence is incomplete, make the smallest reversible assumption and state it in the final ledger.

Classify the scope:

- `greenfield`: no established visual system or the user invites invention.
- `broad-redesign`: current structure may change materially.
- `system-extension`: new work must fit an established design language.
- `polish`: structure is mostly correct; quality is not.
- `focused-fix`: a small, local visual issue.
- `critique-only`: assess without implementing.

Classify these **independently** of scope: ambition (`standard`, `showcase`, `frontier`), identity fidelity (`strict`, `evolve`, `open`), experiential freedom (`constrained`, `broad`), medium, repeat exposure, task criticality, and production budget. Infer from the request and existing contract; ask only when a consequential conflict remains. “Make it extraordinary” grants experiential exploration, not new product facts or a brand replacement. Strict identity plus broad experiential freedom is valid. Ordinary substantial work usually needs 2–3 hypotheses; flagship exploration usually needs 4–6 developed treatments and rendered experiments. Counts are budgets, not creative laws. Tiny fixes and faithful reproductions do not reopen invention.

Read [references/experience-direction.md](references/experience-direction.md) for showcase/frontier work or substantial experiential exploration in any scope. Evaluate conceptual ambition and sensory/craft ambition separately: an ordinary subject can become magnificent through framing, material, light, movement, sound and detail. Do not demand a fictional world or novel metaphor.

## Step 2: Create a technique ledger immediately

Initialize the deterministic run record when a writable workspace is available:

```bash
python scripts/runbook.py init --scope greenfield --task-id '<id>' --summary '<task>' --out visual-design-run.json
```

Use the actual classified scope. Validate the completed ledger before handoff:

For ambitious work inside an existing identity, initialize with `--scope system-extension --ambition showcase --identity-fidelity strict --experience-freedom broad`. These axes change exploration without reopening identity. Record medium, exposure frequency, task criticality and budget in the task context.

```bash
python scripts/runbook.py validate visual-design-run.json --final
```

Track these entries throughout the task:

| Technique | Skill | Status |
|---|---|---|
| External entropy / seed variety | `xenia-creative-seeds` | pending |
| Ambitious directions | `xenia-direction-explorer` | pending |
| Concept-level ambition | `xenia-ambition-amplifier` | pending |
| Fresh-context critic | `xenia-critic-loop` | pending |
| Image enrichment | `xenia-image-enrichment` | pending |
| Motion/video enrichment | `xenia-motion-enrichment` | pending |
| Subtraction | `xenia-subtraction` | pending |
| AI-tell removal | `xenia-ai-tell-audit` | pending |
| Deliberate copy rewrite | `xenia-copy-polish` | pending |

Every entry must end `applied`, `skipped`, or `not-applicable`, with evidence or a reason. “Forgot” is not a valid outcome.

## Step 3: Route by scope

### Greenfield or broad redesign

1. Read `../xenia-creative-seeds/SKILL.md`; generate reproducible external entropy.
2. Read `../xenia-direction-explorer/SKILL.md`; create materially different directions. Do not generate minor palette variants of one layout.
3. For showcase work or a request for an extraordinary concept, read `../xenia-ambition-amplifier/SKILL.md` before convergence. Develop substantial treatments, use fresh stimuli to mutate promising concepts, and preserve the parent/descendant record. Do not reduce the target to a conventional page with effects.
4. Select the strongest direction and experience against product fit, differentiation, usability, feasibility, emotional target, and conceptual/sensory ambition. In autopilot mode, select without blocking on approval and preserve alternatives in the work log.
5. For showcase/frontier or broad experiential work, read `../xenia-experience-lab/SKILL.md`. Enter through a concept or through a material/interaction experiment. Make and compare genuinely different rendered studies; select on evidence, then write the whole-encounter experience score and asset/craft plan before finalizing the brief. Route media early when it is concept-bearing, not only as later enrichment.
6. Read `../xenia-brief-forge/SKILL.md`; validate the contract before the full implementation. A showcase contract must contain `signature_experience` and link the composition/craft evidence. A technical feasibility spike is not art-quality proof: demonstrate intended framing, visual impact and temporal behavior in the defining-moment prototype. Archive the strongest variant before further changes.
7. Produce the complete implementation in the target medium. When a specialized implementation skill exists, pass it the validated brief, signature-experience contract, and exact constraints rather than duplicating its engineering workflow.
8. Capture rendered evidence. For web work, read `../xenia-web-proof/SKILL.md`.
9. Read `../xenia-critic-loop/SKILL.md`; run the bounded critic pass.
10. Consider image and motion enrichment separately. Apply only when they add specific value.
11. When imagery, video, or music is in scope, read `../xenia-media-router/SKILL.md` and route each medium independently. Preserve shared references, art direction, prompt lineage, source files, and the cross-media output manifest.
12. Run subtraction, AI-tell audit, and copy polish in that order. Preserve the defining experience while removing its competition.
13. Read `../xenia-production-gate/SKILL.md`; do not hand off before the gate passes or remaining blockers are explicit.

### System extension

1. Extract the existing system: spacing, typography, color roles, component anatomy, containers, imagery, motion, voice, interaction patterns, and accessibility behavior.
2. Preserve identity, not an assumed ceiling on craft. For constrained routine work, skip broad divergence with that scope-specific reason. For broad showcase/frontier requests, use the creative route above after system extraction, including the experience lab. Explore material, framing, scale, motion, sound and composition within the fixed identity.
3. Use `xenia-brief-forge` to record identity invariants separately from experiential freedoms and protected strengths.
4. Implement, render, critique, subtract, audit tells, polish copy, and run the production gate.
5. Penalize novelty that weakens consistency.

### Polish

Start from rendered evidence. Run `xenia-web-proof` when applicable, then `xenia-critic-loop`, `xenia-subtraction`, `xenia-ai-tell-audit`, `xenia-copy-polish`, and `xenia-production-gate`. Consider image or motion enrichment but do not add assets merely to make the process feel complete.

### Focused fix

Make the smallest coherent change, render the affected state and one neighboring state, and run a focused production gate. Mark unrelated techniques `not-applicable: focused fix`.

### Critique only

Use rendered evidence and the critic rubric. Do not edit. Return ranked gaps, evidence, and a repair sequence. Run deterministic diagnostics first when possible.

## Step 4: Deterministic-first policy

Use this order whenever possible:

1. Existing repository commands, tests, and design tokens.
2. Deterministic suite scripts: random seeds, direction matrix, brief validation, source scans, copy lint, viewport capture, DOM/style inspection, video probing, and gate compilation.
3. Route image, video, and music through `xenia-media-router`. The current explicit provider request wins, then project preference, then user preference. If no preference exists, recommend a reasonable available default by capability class and ask once whether to remember it. Discover built-in skills, MCP servers, installed CLIs, and local renderers from the current environment. Verify availability, supported capability, and billing/auth separately; offer alternatives only when the selected capability is missing or the user asks.
4. One fresh-context critic for aesthetic judgment.
5. Additional agent iterations only when the prior pass produced measurable improvement and a concrete unresolved gap remains.

Never ask a model to “be random.” Never spawn many ideation agents when a seeded direction matrix will do. Never ask a critic to inspect implementation code when the question is visual quality.

## Step 5: Bounded critique

Default maximum: two implementation/critique cycles after the first render, three only for showcase work.

Stop when either condition is met:

- The critic rates the result at least 9/10 against the explicit design contract and no high-severity gap remains.
- The latest cycle improved less than 0.25 points or repeats the same recommendation; report the unresolved tradeoff instead of burning tokens.

Scores organize judgment; they do not establish world-class quality. Never stop on a high average if a protected strength regressed or temporal evidence is missing. Compare the selected baseline and candidate under matched conditions. The critic never decides product truth, legal correctness, or whether invented copy is acceptable.

## Step 6: Enrichment discipline

Images and generated motion are optional outcomes, mandatory considerations.

Apply image enrichment when a specific visual asset materially improves comprehension, brand memory, atmosphere, or product tangibility. Apply generated video only when complex physical/material motion or keyframe interpolation creates value that ordinary code animation cannot produce efficiently.

Apply `xenia-music-enrichment` when sound has a purposeful role. It uses the same provider classes and preference resolution, but never assumes a video or image provider can generate standalone music. Require user-triggered playback, controls, accessible alternatives, and listening verification.

Prefer code-native controls, text, charts, and state transitions. Respect reduced motion. Do not ship generated media that obscures content, degrades load time, or becomes the interface itself.

For showcase work, ambition is not optional. Treat the artifact as a commission for an extraordinary visual experience, not a conventional interface that needs decoration. Preserve product truth, direct primary-task access, and one coherent identity; composition, scale, dimensionality, materials, viewpoint, continuity, and behavior remain open to invention. Choose the simplest implementation that preserves the extraordinary result—not the smallest effect available.

## Step 7: Polish order

Always polish in this order:

1. Remove structural clutter and redundant containers.
2. Remove ornamental clutter and weak effects.
3. Remove stereotyped AI patterns while preserving intentional choices.
4. Rewrite visible copy from product facts and user intent.
5. Rebalance spacing, hierarchy, typography, color, imagery, and motion after deletion.
6. Re-render all relevant states and viewports.

## Session reflection

Before final handoff for a substantial session, follow
[references/session-feedback.md](references/session-feedback.md). Use the existing
run evidence to write a short, sanitized reflection: user corrections, avoidable
operations, observed model/usage facts, preserved strengths, and one testable tool
improvement. Do not reread the full conversation or spawn a reflection agent.
Run `scripts/session_feedback.py finalize <reflection.json>` once per completed
session or explicitly bounded milestone. With a previously authorized reporting
configuration, this automatically opens a deduplicated issue in the Xenia project
repository; otherwise it saves a local outbox record. Never infer the destination
from a client project's origin. Record the issue URL or pending/failure status;
reporting failures do not change the design gate. An ordinary focused correction
updates the current session's reflection rather than creating another issue.

## Final output

Use the format in [references/run-contract.md](references/run-contract.md). The final report must include:

- What changed and why.
- The selected design direction or system constraints.
- Rendered evidence and viewports/states checked.
- Critic score and top resolved gaps, if a critic ran.
- Production-gate result.
- The nine-entry technique ledger.
- Remaining intentional deviations or blockers.
