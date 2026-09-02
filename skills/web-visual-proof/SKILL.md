---
name: web-visual-proof
description: Captures repeatable browser screenshots and runtime DOM/style diagnostics for web interfaces. Use to verify responsive layouts, collect evidence for visual critique, extract visible copy, find overflow or clipping, audit basic accessibility names and contrast, and compare the same states across iterations. Prefer an already available interactive browser for exploratory work; use the bundled Playwright scripts for deterministic evidence, repeatable viewport matrices, or CI.
license: MIT
compatibility: Node.js 20+ and Playwright for bundled scripts. A running web page or file URL is required.
metadata:
  suite: visual-design-skills
  version: "1.0.0"
  role: generic-utility
---

# Web Visual Proof

Rendered evidence outranks source inspection.

## Choose the execution path

- Use the host product's browser tool first for interactive exploration, state setup, and visual debugging.
- Use the bundled Playwright scripts when repeatability matters, when several viewports must be captured identically, or when a machine-readable report is needed.
- Do not use screenshot OCR to recover copy that is available from the DOM.

## Install the local runner

From `scripts/`:

```bash
npm install
npx playwright install chromium
```

The scripts use only Playwright and Node built-ins.

## Capture a viewport matrix

```bash
node scripts/capture.mjs \
  --url http://127.0.0.1:3000 \
  --out .visual-proof/renders \
  --viewports desktop=1440x900,tablet=1024x768,mobile=390x844 \
  --themes light,dark \
  --full-page
```

The command writes PNG files and `manifest.json` with dimensions, URL, theme, reduced-motion setting, timestamp, and file paths. Pass a stable URL and seed test data so iterations remain comparable.

## Collect diagnostics

```bash
node scripts/inspect.mjs \
  --url http://127.0.0.1:3000 \
  --out .visual-proof/inspect.json \
  --viewports desktop=1440x900,mobile=390x844
```

Diagnostics include horizontal overflow, likely clipped text, very small text, approximate text contrast, missing image alt attributes, unnamed interactive controls, fixed/sticky elements, active animation, gradients, shadows, backdrop filters, large radii, pill-like shapes, and broad DOM/component counts.

These are review signals, not a complete accessibility audit. Use the project's normal automated and manual accessibility tooling as well.

## Extract runtime copy

```bash
node scripts/extract-copy.mjs \
  --url http://127.0.0.1:3000 \
  --out .visual-proof/copy.json \
  --viewport desktop=1440x900
```

Feed the resulting copy inventory to `visual-copy-polish` rather than scraping strings from implementation files.

## State discipline

For every material workflow, capture:

- Default/empty state.
- Populated or primary working state.
- At least one important interaction state.
- Loading, error, confirmation, and destructive states when they exist.
- Desktop and narrow layouts; tablet when it has materially different composition.
- Reduced-motion behavior when motion exists.
- Light/dark themes only when both are supported.

Use deterministic fixtures, clock values, random seeds, animation state, and network responses when the app supports them. Mask credentials and personal data before capture.

## Compare fairly

- Keep viewport, device scale, browser, theme, route, data, and state fixed across iterations.
- Capture at the concept's native dimensions when possible.
- Wait for fonts and essential media before screenshotting.
- Do not compare a full-page image to a cropped viewport without recording the difference.
- Store each run separately; do not overwrite the only prior evidence.

Read [references/usage.md](references/usage.md) for argument details and CI guidance.
