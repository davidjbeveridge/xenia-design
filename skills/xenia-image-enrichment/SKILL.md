---
name: xenia-image-enrichment
description: Decides whether a visual design needs imagery, then specifies, generates, selects, and integrates purposeful assets such as product renders, illustrations, textures, scenes, diagrams, or transparent cutouts. Use when a design is visually thin, relies on generic CSS decoration, needs a memorable focal asset, or would communicate better through imagery. Do not generate images merely because an image tool exists; preserve code-native text, controls, charts, and interactions.
license: MIT
compatibility: Uses any user-selected built-in skill, MCP capability, CLI, local renderer, or hosted image service when available; otherwise produces an implementation-ready asset brief.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Image Design Enrichment

Use imagery to carry meaning, atmosphere, or product identity—not to hide weak layout.

## Decide first

Read [references/asset-decision.md](references/asset-decision.md). Apply this skill only when at least one role is explicit:

- Explain a product, object, place, state, or process faster than prose.
- Make a digital product feel tangible.
- Establish a memorable world or atmosphere.
- Provide a central visual object for composition.
- Create a branded asset unavailable from existing sources.
- Replace generic gradients, blobs, or coded patterns with something specific.

Skip when imagery would be filler, duplicate the copy, obscure task UI, create licensing uncertainty, or harm performance without compensating value.

## Asset inventory

Before generation, list every asset with:

- Purpose and page/state location.
- Required content and exact text, if any text belongs inside the asset.
- Aspect ratio and target rendered size.
- Background: opaque, transparent, cutout, or environment-matched.
- Lighting, camera, material, palette, and style relationship to the design brief.
- Safe zones for overlaid UI.
- Responsive crop behavior.
- Accessibility text or decorative status.
- File format, compression, and loading priority.

Use `assets/image-brief-template.md`.

## Generation rules

1. Resolve the image provider through `xenia-media-router`. An explicit provider named in the current request wins; otherwise use the saved project or user preference. The built-in image-generation skill is the default when the client provides it, but any user-selected service is valid. Verify availability, capability, and billing/auth separately; never assume a provider is free or subscribed.
2. Generate the visual asset separately from code-native UI whenever the asset must be reused, layered, cropped, or optimized.
3. Ask for exact aspect ratio, clean edges, coherent lighting, and practical compositing.
4. Request transparency only when the subject genuinely needs to layer into the UI.
5. Generate a matching family for related assets; do not mix unrelated image styles.
6. Avoid visible text in generated imagery unless that text belongs to the depicted object and exact rendering is essential. Verify it manually.
7. Never rasterize functional UI, charts, navigation, forms, or long copy into an image.
8. Do not imitate a living artist or copy a reference's protected identity. Use references for quality, composition, or material language.

If the selected generator is unavailable, return the complete prompt and asset brief, then offer an available alternative only when needed to unblock the requested asset.

## Integrate and verify

- Match image edges, background, lighting, crop, radius, and shadow to the composition.
- Avoid color overlays that wash out a deliberately rendered asset.
- Generate or edit a better-fitting asset instead of forcing a poor crop.
- Provide width/height or aspect-ratio constraints to prevent layout shift.
- Use responsive sources and modern formats where supported.
- Add meaningful alt text for informative assets; use empty alt for decorative assets.
- Render at every relevant viewport. Inspect the focal crop, text contrast, loading behavior, and edge blending.

## Output

Return the asset inventory, prompts/briefs, generated file paths or tool results, integration changes, and evidence that each asset renders correctly. Record a skip rationale when no image is justified.
