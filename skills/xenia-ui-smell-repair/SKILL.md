---
name: xenia-ui-smell-repair
description: Detect and repair generic or gratuitous UI conventions, including ornamental labels, implementation leakage, bogus status indicators, default palettes, excessive containers, decorative icons, hollow copy, and derivative anti-AI styling. Use on existing or newly implemented interfaces when asked to remove AI slop, improve UI craft, or fix UI smells.
license: MIT
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# UI Smell Repair

Make the interface serve its actual task and identity. A pattern is a candidate, not a defect. Preserve distinctive expression, useful information, interaction, accessibility and brand. Do not replace one generic aesthetic with another.

## Scope

- Determine the primary task, audience, canonical design system, relevant states and edit authority. Explicit audit-only requests remain read-only.

## Required detection: two complementary reviews

Perform both reviews on the affected interface, using the complete [repair catalog](references/catalog.md) as a starting point, not a closed list. Neither review depends on a regex hit.

1. **Semantic review (meaning and purpose).** Use reasoning over the actual visible strings, DOM/accessibility tree or native equivalent, component structure, state/data bindings, user tasks, and canonical identity. Evaluate each relevant element in context: what does it communicate, is the claim true, is it redundant, does it expose implementation details, is it appropriate for the audience, and what would be lost if removed? Find novel expressions of the same smells even if the words or implementation differ. Follow state transitions when needed to distinguish real telemetry from decoration.
2. **Screenshot review (visual experience).** Capture real screenshots of representative affected screens, viewports, and relevant states using `xenia-web-proof` or the native renderer. Open and inspect the actual image pixels with a vision-capable reviewer; merely generating screenshots, inspecting DOM metrics, or reading a textual description is insufficient. Evaluate visual hierarchy, density, typography, color, composition, ornament, container nesting, repetition, and combinations of otherwise valid patterns. Look for visual-only smells, including derivative aesthetics, independently of semantic and source findings. Reuse current screenshots when they depict the exact source and state being reviewed.

**Supplemental source scan:** reuse `xenia-ai-tell-audit`'s scanner, including UI-smell candidate signals:
`python path/to/xenia-ai-tell-audit/scripts/scan_source.py ./src --format json`.
Regex is an efficient source locator, not the detector of record. A clean scan does not skip either review; a match alone does not establish a defect.

Reconcile the two reviews and source leads into one deduplicated finding list. Record screen/state, semantic or visual evidence (or both), user cost, concrete repair, and intentional exceptions. A confirmed finding may originate in either review; do not require both to detect the same issue. Prioritize blockers and repeated root causes. Use the same reviewer or appropriate available specialist; do not require separate model calls or agents merely for ceremony.

If screenshots or vision are unavailable, complete the semantic/source work and any authorized fixes supported by that evidence, explicitly mark visual review incomplete, and do not claim a complete audit. If semantic context is missing, mark affected judgments unverified rather than inventing purpose or state.

## Repair

1. Fix task hierarchy and redundant structural wrappers. Prefer existing layout primitives, spacing and typography; keep meaningful grouping and accessible landmarks.
2. Correct misleading state, unnecessary labels, and copy that describes the implementation rather than the task. Preserve security/privacy disclosures, accessibility text, progress, errors, and useful explanatory guidance. Use the project's terminology and `xenia-copy-polish`.
3. Remove or reduce decoration that neither supports the experience nor expresses an intentional identity. Preserve signature media, recognizable iconography and meaningful motion; use existing tokens rather than inventing a new palette.
4. Implement authorized fixes in the actual source, including shared components when safe. Do not merely produce a critique or mechanically replace every match. Keep behavior, semantics, content truth, responsive layout, keyboard access and reduced-motion support intact. No unrelated redesign.
5. Re-capture and visually inspect changed areas under comparable conditions, recheck the meaning and truth of changed elements, and verify affected functional paths and relevant states once. Reuse fresh production evidence. Fix concrete regressions if found; do not loop to eliminate every heuristic match or pursue an arbitrary score. Missing visual or semantic verification stays explicit.

## Done

Return a concise evidence-backed change summary, remaining intentional exceptions or unresolved defects, and actual verification status. Report semantic review and screenshot review status separately, including the actual reviewed screenshot references or the reason they are unavailable. A clean scan alone is not success. For director-led work reuse its existing run, critique and production gate; do not create a parallel workflow. For a focused repair, stop after the scoped changes and proportionate verification.
