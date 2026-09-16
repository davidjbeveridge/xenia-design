# The living exhibition

Removed the sidebar. A floating top navigator now chooses creative stages or opens
the complete searchable skill menu. The active skill owns the full width, with an
outcome-led headline, an authored specimen and working controls. All 19 extensive
descriptions remain under “Inside…” disclosures.

The initial repeated-panel design was repaired after one critique: direction uses
a poster wall, imagery uses a full visual field, and copy becomes a warm typographic
stage. The entrypoint's pearl-centered eight-petal coral opens on interaction.
Image cropping changes SVG viewports, entropy uses the actual drawn random values,
and the demos remain explicitly local illustrations, not agent/provider execution.

## Evidence

- `node site/browser.test.mjs`: all19 demos, sound and colony regressions pass.
- `node site/atlas-pop.test.mjs`: 1440/1096/390/320, no sidebar, sticky top nav,
  complete search, Escape, retained descriptions, crop and next-skill flow pass.
- `python3 -m unittest discover -s tests`: 81 pass.
- `python3 validate_suite.py`: 19 valid, no errors; two unrelated shebang warnings
  in director session scripts. These were not modified in this website task.
- Current renders: `renders/final-*`. Browser diagnostics: `inspect.json`.
- Critic: 6.9/10 **before** the bounded repair; not a score for final renders.

## Technique ledger

| Technique | Status | Evidence / reason |
| --- | --- | --- |
| External entropy | Skipped | Polish route; retained the working creative-seed demo, no need for new random direction draw. |
| Ambitious direction | Applied | Living-exhibition layout; alternatives recorded in plan.md. |
| Concept-level ambition | Applied | Skills show visual consequences before documentation. |
| Fresh-context critic | Applied | critic.json; one bounded repair, not a score-chasing chain. |
| Image enrichment | Applied | Existing coral art reframed; new authored SVG specimens. No new generation calls. |
| Motion/video enrichment | Applied | Explicit specimen state response and motion demo; reduced motion retained. No video generation. |
| Subtraction | Applied | Removed sidebar, repeated headings, mandatory reading wall and uniform staging. |
| AI-tell removal | Applied | Replaced repeated product-panel composition with medium-specific stages. |
| Copy rewrite | Applied | Outcome-led titles; concrete launch before/after; details retained. |

Music unchanged; no new audio quality claim. No publishing or installed-skill changes.

## Gate

Functional/responsive checks pass. Strict artistic production approval is **not
claimed**: the pre-repair critique is below threshold and final repairs were not
independently rescored. The earlier whole-site motion/listening gate also remains
open. This handoff provides the current local implementation for visual review;
it does not silently turn those missing approvals into passes.
