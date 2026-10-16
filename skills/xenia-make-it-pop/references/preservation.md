# Executable preservation: extract, lock, capture, compare

## Why this exists

The owner reported two related regressions: the first TradeAssembly transformation drifted from its identity, and restoring the brand then exposed lost motion; Auto Vos could look stronger while discarding the logo painted on its building or adopting an alien palette. These are owner-reported motivating cases, not new audits performed by this change. The executable tests use explicitly synthetic fixtures.

Creative impact and preservation are independent requirements. No score, improvement in another category, or generic waiver compensates for a missing protected item. Keep the original evidence through subsequent fixes so a repair in one category cannot erase the baseline for another.

## Extract all seven inventories

| Inventory | Extract and protect where applicable | Verification |
|---|---|---|
| Identity assets | Actual logos/wordmarks, variants, original files, real-world signage, proportions, placement roles, and source authority | Loaded/rendered asset fingerprint plus pre/post visual integration review; faithful revectorization requires a review-based plan established before edits |
| Palette | Brand colors and their semantic roles, light/dark variants, background/accent relationships, permitted flexibility | Computed color at protected roles plus whole-composition review to catch a token retained in a corner of an otherwise alien palette |
| Critical content | Name, offer, services, contact details, location, qualification/disclosure text, critical prices and factual claims | Presence of specified normalized visible text; do not freeze incidental marketing copy |
| Functional paths | Entry controls, destinations, links, forms, booking/shop/contact paths, success/error states | Destination checks and exercised behavior with observable outcomes; a link match alone is not end-to-end service proof |
| Interactions | Menus, disclosures, filtering, pointer/hover/keyboard/touch behavior, scroll responses, initial and resulting states | Declared safe actions followed by visible/text/URL outcome assertions |
| Motion | Targets, triggers, characteristic behavior, timing, loops, transitions, canvas/3D/video, normal and reduced-motion variants | Fixed-region frame samples, real playback when captured, and item-specific temporal review; animation declarations do not count |
| Domain realism | Physical/product constraints, materials, geometry, visual truth, reference photographs or product evidence | Explicit source-bound comparison by a human or a vision-capable agent that actually inspects the evidence; never automatic inference from DOM or pixel activity |

Use stable item IDs across both versions. Record why each item is protected, where its authority comes from, and which contexts matter. Add local authoritative documents/images as `authority_files` with `path` and `sha256`; they are checked for drift too. Do not change the business's mark because it looks old. Do not infer permission to rebrand from permission to recompose.

The template deliberately starts **unreviewed** and fails validation. Every category must have reviewed items or an explicit `not-applicable` explanation for the authorized scope. Do not call a category inapplicable merely because extraction failed. Decisions intentionally open to change are not protected items; identify that scope in the extraction notes before locking. Explicitly changed protected requirements need a new approved plan/run, retaining the original archives and the owner's authorization. There is no automatic release or waiver command.

## Tools and execution

`capture-preservation.mjs` uses the existing configured Playwright loader. It accepts declarative selectors/actions only, no caller-provided JavaScript. `--discover` lists candidate identity assets, colors, headings, paths, controls, animations, video/audio/canvas, and known discovery limits. Review source and the actual experience to find CSS-background identities, dynamic states, and non-DOM behaviors that generic discovery misses. Browser discovery cannot decide which facts are critical or infer real-world physics.

`preservation.py` lives in the existing production-check skill, already in Make It Pop's installation dependency closure. It validates the inventory, locks baseline references in the existing workflow, attaches candidate/review references, and recomputes preservation. Python standard library handles the contract; Pillow is needed for motion pixel comparison. The collector uses Node, Python, and configured Playwright/Chromium; no paid provider or additional runtime is introduced.

Run commands from the artifact project. Set `SKILLS` to the installed suite's skills directory, not the artifact directory. Initialize the usual director run first. These are execution examples, not a request to manufacture evidence files:

```bash
POP="$SKILLS/xenia-make-it-pop"
CHECK="$SKILLS/xenia-production-gate/scripts/preservation.py"

# 1. Inspect the original. This does not authorize editing or protect everything found.
node "$POP/scripts/capture-preservation.mjs" --project . \
  --url http://127.0.0.1:8766 --discover --out .visual-proof/discovery

# 2. Complete preservation-plan.json from actual extraction and authority.
python "$CHECK" validate-plan --project . --plan preservation-plan.json

# 3. Capture the still-original artifact with its complete source dependency list.
node "$POP/scripts/capture-preservation.mjs" --project . \
  --url http://127.0.0.1:8766 --plan preservation-plan.json --phase baseline \
  --sources index.html,styles.css,script.js,logo.svg --out .visual-proof/before
python "$CHECK" lock --project . --run visual-design-run.json \
  --plan preservation-plan.json --baseline .visual-proof/before/observation.json

# 4. Transform only after the lock succeeds. Then capture a fresh candidate.
node "$POP/scripts/capture-preservation.mjs" --project . \
  --url http://127.0.0.1:8766 --plan preservation-plan.json --phase candidate \
  --sources index.html,styles.css,script.js,logo.svg --out .visual-proof/after-1

# 5. Inspect before/after and write item-specific preservation-review.json.
python "$CHECK" attach --project . --run visual-design-run.json \
  --candidate .visual-proof/after-1/observation.json --review preservation-review.json
python "$CHECK" verify --project . --run visual-design-run.json \
  --out .visual-proof/preservation-result-1.json
```

The capture directories and verification reports are create-only. `lock` refuses to replace an existing baseline. `attach` records references but still returns nonzero if the comparison fails; attaching is not approval. No review supplied means semantic preservation remains unverified. Re-entry attaches a new candidate and fresh review, never a new baseline. Keep selectors stable or choose robust role/attribute selectors before locking; a structural change that invalidates a probe is a failure to resolve, not grounds for silently dropping the check.

Add `--require-preservation --workflow-record visual-design-run.json --require-workflow --project .` to the normal production compiler invocation, alongside its other required evidence. It reopens the pinned plan and both observations, verifies actual file/source hashes, recomputes pixel activity and checks every item, then applies the strict result. Marked workflows enforce preservation even without the explicit flag. Preservation failures are added after generic waiver handling and cannot be waived into PASS or CONDITIONAL.

## Plan item examples

All items have `id`, `category`, `label`, `rationale`, `contexts` (existing context IDs), and `probe`. Contexts specify a route, viewport, color scheme, and reduced-motion preference. Use distinct normal/reduced-motion plans for a motion target versus its static fallback; do not compare different preferences and call motion preserved.

```json
{
  "id": "hero-motion",
  "category": "motion",
  "label": "Product scene retains its characteristic movement",
  "rationale": "Observed in the original; brand restoration must not remove it.",
  "contexts": ["desktop"],
  "probe": {
    "kind": "motion",
    "selector": "#product-scene",
    "sample_ms": 350,
    "min_changed_fraction": 0.005,
    "actions": [{"type": "hover", "selector": "#product-scene"}]
  }
}
```

Use `asset` for a loaded image or inline SVG (fingerprinted bytes), `color` with a supported CSS `property`, `text` with the exact critical `contains` text, `link` for destination identity, `behavior` with `actions` and `expect`, or `review` for medium-native/semantic constraints. Supported behavior outcomes are `{"kind":"visible","value":"#open-panel"}`, `{"kind":"text","value":"Confirmed"}`, or `{"kind":"url","value":"/contact"}`. The probe selector is the target or resulting state, while action selectors name the controls. Sample motion in a fixed region covering the intended animation, not an unrelated spinner or a region whose only difference is a cursor. Plan sample timing around the actual trigger/duration; a missed animation is unverified, not silently preserved.

## Review contract and honest limits

A review has `plan`, `baseline`, and `candidate` references copied **exactly** from the workflow binding, plus `items`. Each review item has `id`, `context`, `reviewer`, `finding`, and `status` (`preserved`, `regressed`, or `unverified`). The IDs bind findings to the corresponding pre/post item evidence. Identity, palette, motion, and every `review` probe need a preserved finding for each protected context; reported regressions in any category also fail. Never auto-fill positive findings. A new capture invalidates the previous review even when its filenames remain the same.

Images and source files are archived and hash-bound. Machine probes establish narrow facts, not complete perception. Changed pixels show activity, not correct choreography or physical realism; identical asset bytes do not prove suitable placement, absence of clipping, or fidelity to a painted sign. The required inspection handles those judgments. Hashes detect changed inputs; they do not authenticate a dishonest reviewer or prove that an unrelated remote URL served the declared local source. Serve the captured source revision locally or independently verify deployment/source identity. Include all source dependencies; omitted dependencies remain a coverage limitation.

For non-web media, use native export/inspection tools to emit the same observation contract, with native region locators and real render/playback/listening files. Use review probes where no supported deterministic measurement exists. Unsupported collection is a blocker, not permission to fabricate web proof. Screenshots cannot establish hidden behavior, audio, or external service completion.

Remote actions require an explicit `--allow-remote-actions`; all browser writes other than GET/HEAD are blocked. This is not permission to click destructive GET endpoints. Use owned local fixtures for forms, payments, and destructive flows, or separately authorized test systems and native evidence. The collector never brings signed-in browser state. Store captured private content locally; repository publishing permission is not permission to publish client evidence.
