# Visual system: from reference pack to implementation

## Design the system once

1. Inventory workflows, screens, UI states, and repeated components in the project brief.
2. Pick one owned or cleared app shell, two representative cross-screen anchors, and component plates (nav, controls, forms, tables, status, empty/loading/error, dialogs). Make plates from real renders with neutral placeholder copy when possible. Keep state-specific sample text out of plates: even a visually strong edit can transplant a label from an unrelated example. Extract exact tokens from the code or canonical design, not from pixel colors guessed by a model.
3. Human-approve a small coherent set. Version both the visual and code references together. Keep source screenshots separate from approved style references. Keep brand/marketing references out of dense application work.
4. Compile an edit request for each target. Attach the source first for functional truth; attach the approved shell and one or two relevant plates for presentation. Reuse the same approved anchors across sibling states. Do not use the last generated screen as the next reference. If only one region needs changing, try a bounded edit and check for drift outside that region.
5. Render shared components in code once. Compose screens out of the components; don't recreate controls from pixels. Generated copy, chart values, and interactions are not product truth. Compare crops, shell alignment, and shared components side by side. Check focus, overflow, accessibility, interaction, state transitions, and semantic safety separately from image taste.
6. Record concept approval separately from implemented visual proof. Store provider/model/settings, request hash, selected image hash, implementation revision and render links. Rebuild all affected requests after deliberate reference-pack changes; never promote an output automatically.

For component-only requests, use `kind: "component"` on a brief entry and assign its natural-size viewport(s) with `viewports`. Screen entries can name different viewports; omit the field to use the whole pack viewport list. State-specific component coverage can be declared on a target. Keep them in a per-project private workspace unless their rights and publication are clear.

## Test whether anchoring helps

Compile both conditions from the same source and task, with identical tokens, constraints, provider, dimensions, dose of attempts, and review conditions. The source-only condition gets just the screenshot; the anchored condition also gets the shell and approved component plates. Try at least three distinct screens before generalizing. Hold references out of evaluation cases; the shipped synthetic demo proves packet mechanics, not the hypothesis.

Blind reviewers to the condition. Score repeated components and shell, class-appropriate visual polish, and whether the facts/controls still match. Match approved token values in implementation; track state and responsive coverage separately. A visually consistent screen with incorrect controls or states fails. Record disagreement, first-pass acceptance, revisions needed, time, and cost. See [OpenAI image edits](https://developers.openai.com/api/docs/guides/image-generation) and [Gemini image input and editing](https://ai.google.dev/gemini-api/docs/image-generation) for current provider-specific input controls. The compiler itself never sends assets anywhere.

## Calibrate before training the scorer

Gather 20–30 blinded human pair decisions across workflow families, then expand the pool if signal warrants. Include good-but-different pairs, controlled defects, borderline examples, and polished designs that would be unsafe to ship. Freeze unseen workflow families before extracting final scores. Use only owned or cleared images for training; viewing references live in a separate pool. See [research and data](research-and-data.md).

Compare existing prompted and retrieval-augmented judges to a small linear ranker over frozen embeddings. Export locally computed unit-normalizable vectors for A and B to JSONL. Training rows need `pair_id, encoder, product_class, split, group, sha256_a, sha256_b, a, b, winner, source_rights, label_origin`. Use the exact encoder revision for every row, fit each product class separately, and allow 'tie' or 'abstain' as non-training labels. Keep tune/test examples and their image hashes disjoint from training. Tune the abstention margin on validation only. The ranker cannot certify shippability; it emits unknown for both ship votes. Benchmark on held-out workflows and then with identical generation candidates and blind user task tests. No model fine-tuning is necessary.


## Component round trip and consistency

- **Design to component:** isolate a concept, map visible choices to system tokens and an explicit component contract, and implement the real component. Treat colors, radius, padding, text hierarchy and variants as discrete checks. Render isolation and composition at the same viewport and state. Keep keyboard and programmatic semantics in actual code.
- **Component to design:** render the real component in a neutral specimen to guide mockup composition. When the component must remain exact, reserve a layout slot and compose the real component into it. Let the model explore the surroundings rather than repainting the locked component. The same warning variant should match across surfaces; different components should share specified tokens while retaining meaningful distinctions.
- **Evaluate separately:** compare sampled role colors and normalized geometry, then verify exact locks in built DOM. Independently validate copy, values, action availability and state semantics. Use workflow-class-specific rules, don't conflate a close pixel match with a usable UI, and never accept a visually close draft that fails a semantic check.

See the [synthetic live generation and browser evidence](../examples/consistency/README.md).
