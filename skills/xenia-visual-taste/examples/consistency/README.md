# Fieldbook: visual-system consistency pilot

Owned synthetic inputs only. The product name, orders and values are fixtures, not TradeAssembly state. The generator produced raster concepts; this is not a test of a live app or a usability study.

## Observed results

Six live image-generation outputs: stop and revision, each with source-only and anchored references, one generated standalone component, and a follow-up with neutral anchors. The revision pair held the prompt exactly constant; the stop pair had small prompt differences and is directional only. One result per condition; no seed control, repeated runs, blinded raters, or statistical inference. The release tool does not automatically approve any concept.

| Case | Source-only color distance | Anchored color distance | Source-only width error | Anchored width error |
| --- | ---: | ---: | ---: | ---: |
| Stop status | 32.12 | 4.45 | 4.09 pp | 0.01 pp |
| Revision review | 29.15 | 2.99 | 4.09 pp | 0.08 pp |

Color distance is the mean Euclidean distance in 8-bit sRGB space from the approved screenshot over representative 5×5 median interior swatches (canvas, amber warning surface, and teal primary action). Lower is closer; this is not a perceptual or overall quality score. Width is the annotated warning width normalized by canvas width. Coordinates are human-annotated; do not infer element localization or precise CSS from a raster. Originals and exact hashes are alongside the results.

The anchored **revision** result copied “Awaiting workstation acknowledgement” from the stop reference, so it **fails semantic review** despite visual similarity and retaining the supplied numbers. The source-only revision did not copy that label. Both stop outputs preserved 14:32, 14:29, open positions, and the pending stop; neither proved the button works. Both anchored screens retained a closely aligned amber warning and dark teal button; the stop still kept a purple wordmark from the input screen, illustrating that matching these three sampled roles does not make the whole UI consistent.

## Design to component, and back

The isolated [generated component concept](status-concept.png) preserved the intended three elements and copy; panel/button color distance was 2.35 from the approved specimen. It was implemented as one actual warning component containing a badge, body text and link, and rendered alone and alongside a different component type (an events table). The generated image is not running code or used as an interactive element.

Chrome at 1200px and 500px: 30 of 30 scoped component style properties matched between isolation and composition at each width. Warning and events shared five intended geometry/type properties, had distinct semantic fills and aligned bounds. Copy preserved, link target exists in composition, and no measured component overflow. A deliberately changed build produced four drift detections at each width. These checks don't prove full a11y behavior or pixel equivalence.

The follow-up [revision concept](revision-neutral.png) used the neutral shell and an explicit status-label lock. It correctly used “Drawdown exceeds limit” and kept the supplied values, with a color distance of 9.87 and width error of 0.18 pp. The follow-up changed both the input and the prompt, so it tests feasibility, not which intervention made the difference. It still used softer raster edges and cannot prove interaction.

To use a built component in a mockup, export the [neutral rendered specimen](neutral-built-shell.png) so the model can see how the warning, badge, button and table fit inside the shell without borrowing real status or data. For a component that has to match exactly, compose the actual web component in a fixed slot; don't ask the image model to redraw it.

## Reproduce local measurements

```bash
python3 check_raster.py     # macOS and Swift command-line tools
python3 check_roundtrip.py  # Chrome, override --chrome if necessary
```

Review output labels and state against the source fixture, independently of visual metrics. A higher visual score must not compensate for an incorrect status, value or action.

## Exact style contract

The color-distance report above is exploratory, not an acceptance threshold. The
[approved Fieldbook fixture contract](style-contract.json) governs exact style.
The Style Contract check passed all 21 properties at 1200×800 and 390×844;
the drift variant failed six properties, including colors, radii, and padding.
Extraction from the built demo produced a separate proposal and did not change
the approved file.
