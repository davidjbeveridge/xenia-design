---
name: xenia-iconography
description: Design and verify coherent vector icon families grounded in simple visual metaphors, legible at 20px, with accessible functional usage. Use for custom icons, inconsistent icon sets, or icon-led communication.
license: MIT
metadata:
  suite: xenia-design
  version: "3.1.0"
---

# Xenia Iconography

Create a coherent family, not a collection of unrelated mini-illustrations. Inventory meaning, location, state, and whether each icon is informative, decorative, or an interactive control. Reuse an appropriate licensed existing family when it fits; avoid custom work merely for novelty.

Ground each icon in a simple recognizable metaphor. Prefer established symbols for common actions and pair ambiguous icons with text. Explore concepts at the intended display size before adding detail. Do not invent meanings that require the user to decode the brand story.

Define a shared viewBox/grid, stroke or fill approach, optical weight, corner treatment, terminals, negative space, alignment, and active/disabled variants. Deliver clean editable SVG vectors. Keep shapes legible at 20px and check 16/24px when those sizes are used. Adjust optical rather than purely mathematical centering. Inspect both individual glyphs and a contact sheet at actual size and on their real backgrounds.

Do not rasterize controls or trust generated icon sheets as production vectors. Generated studies can inform the concept; redraw, clean, and inspect the actual SVG. Sanitize imported SVG: no scripts, event handlers, embedded foreign content, external resource loads, or unneeded metadata. Preserve a licensed original and record attribution requirements.

Use icons generously where they aid recognition, navigation, or rhythm, not beside every sentence. The visible glyph is not the hit area. Give interactive controls accessible names, keyboard/focus behavior, appropriate target size, and state cues beyond color. Hide decorative icons from assistive technology. Check contrast and recognizability in the actual context.

Return an icon manifest (id, meaning, source/rights, sizes, states, accessible usage), editable vectors, actual-size proof, and integration evidence. For a small change, verify the affected icon and neighboring family, not a full identity redesign.

Reference: [WCAG target-size guidance](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html). A 20px glyph alone does not establish a sufficient interactive target.
