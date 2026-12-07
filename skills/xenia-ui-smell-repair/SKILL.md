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

## Scope and evidence

- Determine the primary task, audience, canonical design system, relevant states and edit authority. Explicit audit-only requests remain read-only.
- Capture the affected rendered interface at representative sizes and relevant states; use `xenia-web-proof` for web or native inspection elsewhere. Inspect the corresponding source, including shared components, tokens and visible strings. Do not invent a render when unavailable.
- Reuse `xenia-ai-tell-audit`'s scanner, including the UI-smell candidate signals:
  `python path/to/xenia-ai-tell-audit/scripts/scan_source.py ./src --format json`.
  Reuse existing scan evidence instead of rescanning needlessly. Regex matches are leads, not instructions to delete; semantic, runtime and layout issues require inspection.
- Read [the repair catalog](references/catalog.md). For each confirmed issue, identify location/state, actual cost to the user, and a concrete edit. Record intentional exceptions. Prioritize blockers and repeated root causes, not count of matches.

## Repair

1. Fix task hierarchy and redundant structural wrappers. Prefer existing layout primitives, spacing and typography; keep meaningful grouping and accessible landmarks.
2. Correct misleading state, unnecessary labels, and copy that describes the implementation rather than the task. Preserve security/privacy disclosures, accessibility text, progress, errors, and useful explanatory guidance. Use the project's terminology and `xenia-copy-polish`.
3. Remove or reduce decoration that neither supports the experience nor expresses an intentional identity. Preserve signature media, recognizable iconography and meaningful motion; use existing tokens rather than inventing a new palette.
4. Implement authorized fixes in the actual source, including shared components when safe. Do not merely produce a critique or mechanically replace every match. Keep behavior, semantics, content truth, responsive layout, keyboard access and reduced-motion support intact. No unrelated redesign.
5. Render changed areas under comparable conditions and verify affected functional paths and relevant states once. Reuse existing production evidence where fresh. Fix a concrete regression if found; do not loop to eliminate every heuristic match or pursue an arbitrary score. If rendering is unavailable, report source-only evidence and the limitation.

## Done

Return a concise evidence-backed change summary, remaining intentional exceptions or unresolved defects, and actual verification status. A clean scan alone is not success. For director-led work reuse its existing run, critique and production gate; do not create a parallel workflow. For a focused repair, stop after the scoped changes and proportionate verification.
