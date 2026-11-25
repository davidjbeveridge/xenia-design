---
name: xenia-visual-taste
description: Compare UI alternatives for the same audience, task, and state with a blinded human-labeling lab, visual model, and product-specific design briefs. Use to distinguish polished but generic UI from work you would actually ship, without claiming AI authorship or proved usability.
license: MIT
compatibility: Python 3.10+; optional OpenAI-compatible vision model.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Visual Taste

Run from this skill directory:

```bash
python3 scripts/taste_lab.py validate examples/demo/manifest.jsonl
python3 scripts/taste_lab.py serve examples/demo/manifest.jsonl --out /tmp/xenia-taste-labels.jsonl
python3 scripts/taste_lab.py brief examples/tradeassembly-studio/brief.json --screen strategy-research > /tmp/studio-generation-brief.json
```

Open the printed URL. Choose A, B, tie, or insufficient evidence; separately decide if each is shippable. The bundled screen pairs and product are synthetic.

Run a local vision model with:

```bash
python3 scripts/judge.py --model YOUR_VISION_MODEL --a examples/demo/review-a.png --b examples/demo/review-b.png --class paper-trading-workstation --task 'Decide whether to promote the revision' --state 'candidate exceeds risk limit' --url http://127.0.0.1:1234/v1/chat/completions
```

The judge gets both image orders. Disagreement abstains; a preference and a ship decision are separate. Optional contexts, evidence, and pinned human references support calibration. No remote images without explicit opt-in and authorization.

1. Export a task brief for the design generator. Establish palette/type/spacing, icon grammar, table and status semantics, motion, and component contracts first. Use that version across pages. Image generators produce concepts, not implemented interactions.
2. Render candidates with Xenia Web Proof or an isolated authorized browser. Compare the same task, data, state, and viewport. Use crops for detail; capture text and interaction states separately. A still cannot prove interaction, accessibility, or usability.
3. Label hard examples: elegant but generic, restrained designs you'd ship, and distinctive designs you'd reject. Keep source rights, product/task families, and identical image bytes isolated across splits. No restricted/private assets in training.
4. Freeze held-out labels. Evaluate unchanged model settings on test pairs, adding each canonical pair_id to its output. Run `python3 scripts/score.py --labels heldout.jsonl --predictions judgments.jsonl` to measure abstention, preference agreement, and false ship decisions separately. Don't average away critical safety or accessibility failures.
5. Iterate weak screens, inspect their components in context, and preserve functional semantics. Measure human agreement before using the judge as a quality gate or proposing fine-tuning.

Manifest rows: `id, task_id, product_class, task, state, a, b, source_rights, split?, group?, source?`. Images must sit beneath the manifest directory. See [research and data](references/research-and-data.md).

## TradeAssembly

The [Studio preset](examples/tradeassembly-studio/brief.json) is planning only. Do not touch the active F2 checkout, account, profile, release, or app. After explicit permission, capture in a disposable isolated setup with synthetic data. Preserve Paper/live separation, confirmations, and stop semantics.

For implementation coverage, run `taste_lab.py coverage BRIEF EVIDENCE.json`.
Evidence includes `design_system_revision` and `renders[]`; each row has
`screen_id`, `state`, matching `design_system_revision`, `kind` (only
`rendered` counts), relative `image`, and covered `components`. The command
lists every missing state or component, fails on gaps, and rejects mixed system
revisions. A generated concept cannot clear this gate.

## Visual design system and offline generation plans

Use one approved visual pack (actual shell and component images, plus exact tokens)
for all sibling screens and states. The [visual-system workflow](references/visual-system.md)
covers visual anchors, repeatable edits, design-to-code, and a controlled consistency test.

```bash
python3 scripts/visual_pack.py examples/demo/visual-pack.json examples/demo/visual-brief.json > /tmp/anchored.json
python3 scripts/visual_pack.py examples/demo/visual-pack.json examples/demo/visual-brief.json --condition source-only > /tmp/source-only.json
```

Plans identify the source and approved visual references in upload order, lock
their hashes, and report missing inputs for each state and viewport. They do not
call a provider or count as rendered implementation. Resolve image paths against
the pack directory; no remote upload without authorization. Render shared
components in code and use the existing coverage command to audit implementation.

Optional preference baseline (frozen embeddings computed separately, no chatbot fine-tuning):

```bash
python3 scripts/preference_head.py train labeled-embeddings.jsonl --encoder exact-encoder-revision --product-class YOUR_CLASS > /tmp/taste-head.json
python3 scripts/preference_head.py predict /tmp/taste-head.json heldout-embeddings.jsonl --margin 0.1
```

The margin above is illustrative; select it on validation, not held-out labels.

## Authority and exact verification

**Written spec > approved visual references > generated concepts.** Check specified
color codes, fonts, sizing, borders, shadows and spacing exactly in the actual
browser. A screenshot can illustrate or suggest a proposed spec; it cannot override
one or prove exact conformance. Use taste/similarity only where the spec is silent.
Changing a locked design choice means updating and reviewing the spec first.

```bash
node scripts/style_contract.mjs check examples/consistency/style-contract.json examples/consistency/roundtrip.html
node scripts/style_contract.mjs extract examples/consistency/style-contract.json examples/consistency/roundtrip.html
```

The check exits 1 for drift or missing targets, 2 for invalid specs or failed
inspection. Extraction creates a **proposal**, never mutates the locked file.
For extraction-only selectors, use null property values in a proposed template.
Use explicit longhand computed style values; equivalent color formats are
normalized by the browser, with no distance threshold. Run per required
viewport/state. Font-family is the resolved CSS stack, not proof of which glyph
fallback painted a particular character. Finish browser interaction and text
legibility checks separately.

To require the written contract for generating concepts, save
`style_contract: {revision, sha256}` in the visual pack and give `visual_pack.py`
the same approved contract via `--spec`. Changes to that contract require a new
revision and digest in the visual pack. The generation plan is not a shipping gate.

For requests like “build me a UI like [product],” follow
[Similar, not a copy](references/similar-not-copy.md).
