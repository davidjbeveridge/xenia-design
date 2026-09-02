# Web Visual Proof usage

## Shared arguments

- `--url URL` — required page URL, including `file:///...` when appropriate.
- `--out PATH` — output directory for capture or JSON file for inspect/copy.
- `--viewports name=WIDTHxHEIGHT,...` — viewport matrix.
- `--viewport name=WIDTHxHEIGHT` — one viewport for copy extraction.
- `--wait-ms N` — deterministic delay after load and selector readiness.
- `--ready-selector CSS` — wait for a page-specific readiness marker.
- `--timeout-ms N` — navigation/selector timeout.
- `--headers JSON` — extra HTTP headers as a JSON object.

Capture also accepts:

- `--themes light,dark`
- `--reduced-motion reduce|no-preference`
- `--full-page`
- `--clip x,y,width,height`
- `--hide-selector CSS` (repeatable)
- `--mask-selector CSS` (repeatable)
- `--output-prefix NAME`

Inspect also accepts:

- `--themes light,dark`
- `--max-evidence N`
- `--minimum-font-px N`
- `--minimum-contrast N`

## Authentication and state

The scripts intentionally do not contain a login agent. Prefer one of:

1. A deterministic test route or fixture mode.
2. Playwright `storageState` added by the local project wrapper.
3. A page-specific bootstrap script in the product repository.
4. Manual browser setup followed by the host browser's screenshot tools.

Do not put secrets in command history, screenshot names, manifests, or committed fixtures.

## Motion

Capture defaults to `reduce` so animated elements settle consistently. Use `--reduced-motion no-preference` only when motion itself is under review. For exact animation frames, add a product-specific deterministic clock or class; arbitrary sleep is not frame control.

## CI

A stable proof job should:

1. Build and start the application with deterministic data.
2. Wait for a health endpoint.
3. Capture named states and viewports.
4. Run `inspect.mjs`.
5. Feed reports to `production-design-gate`.
6. Upload evidence as CI artifacts.

Pixel diffs are useful for regressions but do not replace visual judgment. Font rendering and platform differences can create noise; pin the runtime or use structural thresholds.

## Diagnostic limits

The built-in inspector is deliberately dependency-light. It does not replace axe, full WCAG testing, screen-reader testing, keyboard testing, browser matrix testing, performance profiling, or a design critic. Low-contrast calculations are approximate when text sits over images, gradients, transparency, canvas, or video.
