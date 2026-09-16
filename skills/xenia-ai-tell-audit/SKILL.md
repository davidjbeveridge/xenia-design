---
name: xenia-ai-tell-audit
description: Audits a rendered interface and its source for stereotyped machine-generated design patterns: generic composition, excessive cards, pills, gradients, glass, glow, decoration, motion, and vague marketing copy. Use when a design looks templated, overproduced, suspiciously familiar, or needs a final anti-cliche pass. The bundled scanner reports evidence and pattern clusters; it never assigns an “AI probability” and never removes an intentional signature move automatically.
license: MIT
compatibility: Python 3.9+ for source scanning. Rendered screenshots and xenia-web-proof diagnostics improve the visual review.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia AI Tell Audit

Find median defaults. Preserve deliberate design.

## Principle

An “AI tell” is a review signal, not proof of authorship and not an automatic defect. Gradients, rounded cards, glass, glows, badges, centered heroes, and polished copy can all be valid. They become a problem when they are unearned, repeated, mutually incoherent, or substituted for product-specific design decisions.

Do not produce an “AI-generated percentage.” Report visible or source-backed evidence, its design cost, and the appropriate action.

## Deterministic source pass

Run the scanner before aesthetic judgment:

```bash
python scripts/scan_source.py ./src --format json --out ai-tell-source.json
```

The scanner detects candidate patterns and clusters. It does not decide whether a signal should be removed.

For web interfaces, also use `xenia-web-proof` to collect computed-style and DOM evidence. Source code can miss runtime component repetition; screenshots can miss hidden or responsive variants.

## Visual pass

Review all supplied states and viewports using [references/tell-catalog.md](references/tell-catalog.md). Check five layers:

1. **Composition:** default centered hero, text-left/mockup-right, repetitive card grids, disconnected bands, no visual tension.
2. **Component anatomy:** every item in a rounded floating box, pill labels everywhere, nested containers, ornamental status chips.
3. **Surface treatment:** gratuitous gradients, glass, glow, blur, giant shadows, soft purple/blue haze, decorative grids or blobs.
4. **Motion and imagery:** ambient movement everywhere, floating objects, generic 3D forms, stock-like generated scenes, effects that do not explain state.
5. **Voice:** vague claims, interchangeable headings, generic CTA labels, fake precision, pseudo-technical microcopy.

## Decision rule

For each signal, choose one:

- `keep`: it is necessary, system-native, or a deliberate signature move.
- `reduce`: the idea is valid but over-applied.
- `replace`: a product-specific pattern would communicate better.
- `remove`: it contributes no meaning or identity.
- `investigate`: evidence is insufficient.

Prioritize clusters over isolated details. One gradient is rarely the problem; a centered gradient hero, floating glass cards, sparkle icon, vague headline, and animated blobs together usually indicate that no coherent direction was chosen.

## Repair order

1. Fix generic composition and hierarchy.
2. Flatten redundant containers.
3. Remove effects that are not tied to the selected direction.
4. Replace generic imagery or iconography with product-specific evidence.
5. Simplify motion.
6. Hand off copy signals to `xenia-copy-polish`.
7. Re-render; do not judge cleanup from source alone.

## Output

Return:

- Deterministic scan report.
- Signal ledger with evidence, decision, and rationale.
- Pattern clusters ranked by impact.
- What was intentionally preserved.
- Before/after renders when edits were made.
- Any design-system constraint that explains a retained signal.
