---
name: xenia-subtraction
description: Removes visual, structural, textual, and motion elements that do not earn their place. Use when a design feels cluttered, overexplained, container-heavy, effect-heavy, repetitive, or generically “polished.” It inventories elements, ties each to user value, removes or merges weak items in reversible passes, and rebalances the remaining composition. Use directly for a reduction or minimalism pass.
license: MIT
compatibility: Instruction-only. Rendered screenshots and DOM/component inventories improve results.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Design Subtraction

Restraint is an active design decision. Do not confuse “minimal” with empty, pale, or under-informative.

## Evidence first

Capture the current surface and, when possible, collect a DOM/component inventory with `xenia-web-proof`. Duplicate the work or create a reversible commit before deletion.

Create an element ledger using `assets/element-ledger.csv` or an equivalent table. For every visible element, record:

- User or business purpose.
- Whether another element already serves that purpose.
- Cost in attention, space, complexity, or maintenance.
- Decision: keep, merge, simplify, move, or remove.

Do not invent a removal quota. Delete based on value.

## Subtraction passes

Run in order, rendering after each pass.

### 1. Structure

- Remove duplicate sections, repeated explanations, and redundant navigation.
- Flatten nested cards, wrappers, panels, and framed groups that do not clarify hierarchy.
- Prefer open layout, lists, rails, tables, bands, or whitespace when a card adds no semantics.
- Merge repeated component families.

### 2. Content

- Remove labels that repeat obvious imagery, headings, or control state.
- Collapse duplicate proof, metrics, feature descriptions, and CTA language.
- Keep necessary instructions, error prevention, legal content, and accessibility text.

### 3. Decoration

- Remove unearned glows, gradients, borders, shadows, floating shapes, sparkles, abstract blobs, and ornamental icons.
- Reduce competing accent colors.
- Keep a strong visual effect when it is the direction's intentional signature move.
- For a showcase `signature_experience`, remove the elements competing with the defining moment before reducing that moment. Reduce incidental detail listed in `may_simplify` before weakening anything listed in `must_survive_simplification`; any deeper downgrade requires an explicit contract revision.

### 4. Controls

- Prefer platform or design-system controls over bespoke controls that are harder to understand and worse to operate.
- Remove secondary actions from the primary path; relocate rather than delete when still necessary.
- Preserve keyboard, focus, labels, and touch targets.

### 5. Motion

- Remove ambient or repeated animation when its attention/performance cost exceeds its purpose; state communication is not the only valid purpose.
- Keep motion that carries atmosphere, emotional rhythm, material presence, spatial continuity, action feedback or a central concept. Preserve authored rest as well as spectacle.

## Rebalance

Deletion changes composition. Revisit typography scale, spacing, alignment, image crop, rhythm, and responsive behavior. Do not leave holes where deleted elements used to be.

## Verification

For experiential work, use the experience lab to archive the strong baseline and compare before/after at matching dimensions, time, scroll and input trace. Do not declare a regression in a protected quality an improvement because a generic score rose. Confirm that:

- The primary job is faster to identify.
- Required information and actions remain available.
- Hierarchy is stronger.
- The design has fewer competing focal points.
- Empty space feels intentional.
- Mobile layout improves or remains coherent.
- Accessibility does not regress.

Return the ledger, removed/merged items, before/after renders, and any consciously retained “excess” that carries identity.
