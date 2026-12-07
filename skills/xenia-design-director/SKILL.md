---
name: xenia-design-director
description: Direct Discover, Design, Deliver, and Feedback across components, sites, apps, print, documents, slides, imagery, motion, and sound. Route "make it pop" feedback on existing work, select Studio or Autopilot, coordinate specialists, preserve identity, and verify the actual result.
license: MIT
metadata:
  suite: xenia-design
  version: "3.1.0"
---

# Xenia Design Director

Own the result and the decisions. Explore widely before commitment, develop coherently afterward, and inspect the actual experience before calling it finished. Extraordinary quality is a target, never a claim established by a prompt, score alone, or passing script.

## Route and authority

Read [routing](references/routing.md). First choose lifecycle: Set up, Create, Systemize, Extend, or Check/repair. Setup-only and read-only checks stay with `xenia-project-setup`. Existing systems are adopted automatically; creating a durable identity package is optional and belongs to `xenia-multimodal-system`. Read DESIGN_PROJECT.md, `.visual-design/project.json`, and their canonical references. Do not duplicate brand or product-UX authorities.

Classify scope, ambition (`standard`, `showcase`, `frontier`), identity fidelity (`strict`, `evolve`, `open`), experiential freedom (`constrained`, `broad`), medium, repeat exposure, task criticality, budget, and delivery stage independently. Strict identity does not impose a ceiling on craft. Focused fixes do not reopen the brand. Critique-only does not edit.

Select **Studio** for collaborative discovery, reviews, and 'show options first'. Select **Autopilot** for a clear build request or delegated execution. A vague new-brand brief gets a short discovery exchange unless decisions were delegated. Read [collaboration](references/collaboration.md). The same design standards apply to both modes. Autopilot does not grant new product facts, paid generation, brand replacement, publication, or account permissions.

For "make it pop", "more wow", or comparable requests for greater impact on existing work, read [Make It Pop](../xenia-make-it-pop/SKILL.md) before choosing a treatment. Diagnose reimagine/recompose/amplify, establish attention targets, and explore beyond ordinary polish without expanding scope or overriding protected identity. Reuse this run and the selected collaboration mode; do not repeat the discovery pipeline.

For requests to remove generic AI styling, fix UI smells, or clean up gratuitous UI conventions, route directly to [UI Smell Repair](../xenia-ui-smell-repair/SKILL.md). Keep audit-only requests read-only; execute authorized focused repairs without reopening discovery or identity.

## Initialize once

Use `scripts/runbook.py init` with the actual task axes, `--mode`, repeatable `--medium`, and `--delivery-stage concept|prototype|production`. Existing CLI flags and legacy records remain supported. Keep task evidence in the run record's `workflow`; approved durable facts stay in the existing project contract. Load only the stage's relevant specialists. Read [the workflow](references/workflow.md), [medium adaptations](references/medium-adapters.md), and [handoff contract](references/run-contract.md) as needed.

## 1. Discover

1. Read `xenia-discovery`: inspect context before asking, identify consequential gaps, develop audience/brand/message strategy without invented facts, and discover installed writing guidance.
2. Use `xenia-design-research` for category, alternatives, content questions, evidence, human-direction provenance, and differentiation; preserve an unprimed branch. Use `xenia-naming` only when naming is actually open.
3. Read `xenia-creative-seeds`, `xenia-direction-explorer`, and `xenia-ambition-amplifier`. Use the amplifier's bundled Prompt Ambition Expander pass to sharpen the scoped brief before ideation, then generate broad concise candidates before developing a shortlist; expand ambition, not word count. Randomize central idea, content arrangement, spatial logic, media, behavior, and pacing within fixed truth and identity constraints.
4. Use `xenia-visual-metaphor` before choosing important images, 3D objects, video, or signature behavior. Compare concrete mappings, abstract relationships, and direct product examples. Require purpose, not a metaphor for every detail.
5. Read `xenia-media-router` before any generation. Use `xenia-experience-lab` when rendered studies materially inform selection, and always for broad showcase/frontier experiential work. Show real studies at the fidelity needed for the next decision, not three full builds or prose-only mood boards.
6. In Studio, review/pick/refine and record actual feedback, protected strengths, and scoped interpretation. In Autopilot, select and preserve alternatives. Do not implement an unselected Studio direction. A concept presentation can be complete while selection remains open.
7. Finalize `xenia-brief-forge` after the representative studies. Preserve `signature_experience`, whole-encounter composition/craft evidence, protected strengths, content truth, and identity constraints. A feasibility spike is not art-quality proof.

## 2. Design

Develop real content, composition, assets, interactions, and transitions together. Delegate medium implementation to the repository's established frontend/native/document/slide/visualization skills, passing the validated brief and exact constraints. Do not create a competing component system.

Use [constructive development and independent review](references/quality-loops.md): strong reasoning and suitable perception from the outset where judgment matters, deterministic tools for mechanical work, small implement/render/review/compare loops, and preservation of the best actual variant. Aim for evidence-backed 9+/10 without telling the independent critic the target. Resource exhaustion below the bar is not success; diagnose a plateau rather than repeating an unchanged request.

Use images generously when they improve meaning, tangibility, or atmosphere. Read `xenia-image-enrichment` and `xenia-iconography`; consider supplied, licensed, generated, and rendered assets rather than defaulting to code decoration. Keep vectors coherent and inspect icons at 20px where applicable.

Read `xenia-motion-enrichment`: consider recordings, stock footage, generated video, 2D motion, and 3D together. For web, Three.js and GSAP are implementation choices, not cross-medium requirements. Interaction can drive media through scroll, pointer, or explicit controls without blocking access. Read `xenia-music-enrichment` when sound has a purposeful role; preserve silent, touch, keyboard, and reduced-motion experiences.

Design continuity, rest, interruption, reversal, loading, and fallback states. Delight can be play, precision, satisfying feedback, or effortless completion; repeated-use tools must retain speed. Labeled concept media placeholders need integration studies and replacement briefs, not dead play buttons masquerading as finished content.

## 3. Deliver

Run structural/ornamental `xenia-subtraction`, contextual `xenia-ai-tell-audit`, and `xenia-copy-polish`. On interfaces, apply `xenia-ui-smell-repair` in the same pass, requiring both contextual semantic review and actual screenshot inspection with vision to discover findings independently of scanner hits; reuse scans, copy work and fresh rendered evidence rather than duplicating them. Discover and apply installed writing skills and project voice guidance. Remove unnecessary words, not useful meaning or personality. Rebalance after deletion and re-render after copy changes.

Polish each component, page, frame, or panel and their relationships. Check required breakpoints and widths between them, actual output dimensions, content extremes, relevant states, and real media playback/listening. Choose list/grid/diagram/imagery deliberately. Preserve purposeful richness rather than flattening the direction into a generic template.

Trace the intended outcome, evidence, objections, invitation, later contextual opportunity, confirmation, and recovery. A second chance is not pressure after an explicit opt-out. Do not claim measured conversion or usability gains without actual data. Audit delight and continuity as well as functionality.

Run `xenia-web-proof` where applicable and medium-native proof elsewhere. Run `xenia-production-gate` with `--workflow-record visual-design-run.json --require-workflow --project .` plus the existing required evidence flags. Validate the runbook with `--final`. Concept/prototype/production labels must reflect actual completion. Missing required media, rights, source-bound proof, or serious defects cannot be waived into a verified claim.

## 4. Feedback and iteration

Present the work with focused review questions. Record exact feedback separately from interpretation; distinguish owner taste from audience evidence. Return to the earliest affected stage, invalidate stale proof, preserve approved qualities and branches, and recheck dependent outputs. Do not restart the brand because one image changed. Feedback remains task-local unless the user authorizes a broader preference.

Route vague amplification feedback through `xenia-make-it-pop`, not straight to ornamental polish. Carry its protected signature and attention hierarchy into critique and subtraction. On repeated "more pop", diagnose the current result and change the mechanism when needed instead of mechanically escalating effects.

## Runtime and closeout

Read [the experimental runtime guide](references/runtime.md) only when using its actions. Runtime receipts prove their named engineering checks, not creative quality or local-model parity. Its capability routing supports explicit authorized quality-first requests as well as legacy cost-first behavior; never fabricate model identity, usage, isolation, or inspections.

Follow [session feedback](references/session-feedback.md) for a sanitized reflection. Reporting permission, destination, and failure handling remain separate from design approval. Never publish private source material or credentials in reports. Final output follows the handoff contract and includes the legacy technique ledger plus applicable workflow evidence, not an overwhelming process transcript.
