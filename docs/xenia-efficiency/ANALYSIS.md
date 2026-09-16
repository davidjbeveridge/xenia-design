# Xenia: less inference, stronger creative outcomes

## Finding

Xenia should become an executable design workbench with a small judgment layer.
Today it is primarily a capable agent following a large set of prose contracts,
with useful deterministic scripts around the edges. The scripts make individual
steps cheaper; they do not yet make the overall process reliably cheap or reliably
excellent.

The biggest opportunity is to stop asking the model to reconstruct intent, choose
the next tool, maintain evidence, and write glue code on every step. Preserve model
judgment for interpreting the commission, developing a few meaningful concepts,
choosing among rendered alternatives, and resolving ambiguous feedback. Make the
rest an explicit, resumable program.

**A smaller local model producing frontier-quality results is a credible research
target, not a result established by these sessions.** These records contain no
controlled local-model comparison. Better scaffolding can remove substantial
avoidable inference; aesthetic judgment and novel concept generation still need
measurement.

## What was audited

Session A is “Build Visual Design System” (`01a0653e-93b6-7973-923c-12b0846cec31`).
Session B is “TA Design System” (`01a081ba-d3d6-72f0-812f-ed724bfbd47b`). The raw
JSONL files, rather than task summaries, are the evidence. Session A was active;
this is a bounded snapshot, not a claim about its eventual completion.

| Coverage | A | B |
|---|---:|---:|
| Root plus discovered descendant sessions | 21 | 50 |
| Last root snapshot timestamp, UTC | 2026-09-12 03:31:37 | 2026-09-12 03:28:41 |
| Last root ordinal | 3209 | 12606 |
| Root user messages after context/skill injection removal | 18 | 73 |
| Recorded model-facing tool calls, including children | 804 | 2,511 |
| Completed runtime operations, including children | 922 | 3,059 |
| Compactions recorded across the tree | 3 | 18 |

The two operation inventories overlap: **do not add 3,315 calls to 3,981 runtime
operations.** An `exec` call may contain several shell operations, edits, or browser
actions. The inventory retains both levels, operation IDs, ordinals, timestamps,
exact private inputs, input hashes, status, and replacement recommendations.
Runtime operation IDs and response usage IDs were checked across all 71 snapshots:
no duplicates. All discovered descendant files were available. Two failed Spark
sessions contained no recorded token usage; absence is not a billing claim.

Private evidence lives at
`/Users/davidjbeveridge/Documents/Codex/2026-09-12/xenia-efficiency-private/`.
Each session has `snapshot.jsonl`, `calls.csv`, `operations.csv`, `usage.csv`,
`user-messages.csv`, `delegations.csv`, and `summary.json`; `audit.json` indexes the
whole set. `index.html` provides a searchable operation explorer, with links to
the complete CSV inputs. These files contain private task material and must not be committed or
attached to issues. Ordinal references below resolve against those snapshots.

The reusable extractor is
`skills/xenia-design-director/scripts/session_audit.py`. It classifies every
recorded runtime operation, retaining multi-label tags because many shell calls
mix work. Classification is a heuristic inventory, not proof that an entire
operation can be replaced without judgment. Static nested-tool names are lexical
evidence, not invocation counts. Recorded output characters are not token counts.
Child snapshots were taken sequentially, so this is not a transactionally atomic
snapshot of an active tree.

## What the user had to supply

The important distinction is between missing requirements that a system should
discover, aesthetic preferences that become known through comparison, and genuine
changes of direction. Treating all three as agent failures would produce a rigid,
over-questioning system.

| Repeated intervention | General system improvement | Evidence |
|---|---|---|
| Stronger ambition, wider divergence, random inputs, more visual impact | Infer an explicit ambition budget; require materially different *rendered* treatments before convergence. Identity fidelity must not suppress experiential freedom. | A134/1339/2212/2844; B1752/2812/8675 |
| More specific color, brighter values, different surfaces; “color picker” meant direct color controls, not preset themes | A token-linked live inspector with per-role controls, contrast feedback, undo, persistence, and export. Ask preference through comparison instead of repeated code regeneration. | B1711–3034, especially 2358/2372/2462 |
| A palette unintentionally evoked an existing organization | Record negative associations and compare candidate references. Perceptual palette distance is a useful filter; cultural/brand association remains a judgment check. | B2282/2351 |
| Preserve the right application layout while changing its visual theme | Separate surface topology and product facts from skin. Render multiple themes over one canonical application fixture. | B2885/3034 |
| Real circles, legible headings, correct spacing, mobile layouts, unobstructed text | Geometry, overflow, hit-area, typography, contrast, and occlusion tests should precede aesthetic review. Test intermediate widths, not just phone and desktop endpoints. | B2783/3129/6621/9058/10709/12570 |
| A complete component library, editable storyboard, modular implementation, canonical assets and system adoption | Establish deliverable topology and ownership at intake. Generate token projections, component/state inventory, asset imports, and adoption checks from a shared manifest. | B3162/3223/3240/4666/4753/4764 |
| Mild hover feedback, scroll behavior, nuanced link behavior, parallax | An interaction grammar with explicit purpose, amplitude, trigger, interruption, and reduced-motion policy; expose parameters rather than hand-editing each response. | B4079/4412/4534/9058/10775 |
| Restore a stronger animation candidate instead of continuing a weaker one | Pin selected/protected variants; compare candidate and baseline under the same camera, viewport, time, and input trace. Require a reason and comparison evidence before replacing a protected strength. | B9058 |
| Start with something recognizable, preserve objects through transformation, use a specific rendering technique | Translate adjectives into a representation contract: subject, abstraction level, construction method, material, lighting, camera, continuity, and forbidden shortcuts. Prototype the hardest transition first. | B9629/9683/9710/9722/9901 |
| Center different animation states consistently; control fades, overlays, logo/form relationship, scroll distances | Shared scene bounds and semantic anchors; a timeline/state graph and deterministic camera/layout fitting. Capture boundary and midpoint frames automatically. | B10463/10709/10775/10887/11066/11334 |
| Make all demo states discoverable; buttons and scroll should control the same sequence | One state machine with adapters for scroll, buttons, keyboard, autoplay, and reverse scrub. Avoid unrelated state stores for each input modality. | B10862/11334/12165 |
| Product demos must resemble real product screens, with credible data and a distinct agent surface | A schema-derived fixture builder and a product-frame boundary. Campaign copy stays outside product chrome; example data is coherent across states. | B2885/11119/11334 |
| Emotional specificity, concrete customer outcomes, less abstract language, stronger CTA | A messaging contract: situation → felt tension → desired outcome → product mechanism → evidence → action. Generate bounded variants from real audience facts, then judge resonance. | B8675/9629/9672/10862/11202/11238/11334 |
| Remove unrequested friction and awkward customer-facing implementation language | Model the primary conversion path explicitly, with minimum necessary inputs and contextual disclosure placement. Do not derive public copy from internal architecture notes. | B9058/10862/11066/11334/12165 |
| Remove or change previously accepted positioning, pricing statements, product hierarchy, or icons | Version claims and product taxonomy, then propagate the change. These are legitimate evolving requirements, not all preventable rework. | B11679/11749/12462 |
| Use subscribed providers, correct account/session, distinguish configuration from capability | Capability adapter with independent service/interface/auth/cost/readiness facts, stored preferences, and exact target repo/install provenance. | A8/32/439/708/886/970/2195 |

A preference is not a universal design law. “Sans serif,” a specific primary color,
light surfaces, a preferred menu position, or removing one visual should be scoped
to the commission unless explicitly saved more broadly. The reusable learning is
how to expose, preserve, and verify those preferences. Do not bake either site's
visual style, product vocabulary, or animation subject into Xenia defaults.

The most expensive user contribution was often **art direction expressed as a
technical correction**. “This looks like a video game” and “you cut up images”
were not requests for another adjective in a prompt. They rejected the rendering
representation. The system needed a technique decision and a visual proof before
full implementation.

Copy had the same problem. A generic promise can pass forbidden-word lint and
still fail to speak to the customer's experience. Deterministic copy tools should
check coverage, provenance, repetition, and claim boundaries. A small model can
draft alternatives; resonance needs comparison and user or qualified critic
judgment. Keyword insertion is not a substitute for empathy.

## Every operation: replacement map

The final ledger covers all 3,981 completed runtime operations. The categories
below are mutually exclusive primary classifications; secondary tags remain in
the CSV. Every row has an exact-input hash, source pointer, candidate execution
route, and replacement recommendation. The initially unclassified operations were
inspected and the classifier expanded for asset compilers, fixture calculations,
dependency synchronization, environment probes, and process startup.

| Primary family | Count | Existing deterministic portion | Better execution |
|---|---:|---|---|
| Discovery/read | 856 | File search, excerpts, JSON queries, capability inventories | A scoped evidence index keyed by content hash. Retrieve changed sections, not whole policy or source files repeatedly. |
| Repository/install/dependency operations | 255 | Git, copying, archives, package installation, consumer synchronization | An explicit transaction/preflight with exact targets and receipts. Reuse locked dependencies and preserve owning repo gates. |
| Verification | 1,020 | Builds, tests, type checks, schema checks, source checks | Dependency-aware gate runner; targeted checks during iteration, required full gates at integration. Reuse results only when all relevant inputs/environment match. |
| Source edits | 1,001 | Structured token changes, boilerplate, fixture generation, repetitive projections | Parametric compilers and constrained patch tools for settled designs; lightweight coding model for bounded novel implementation. Root decides representation and composition. |
| Browser/rendered proof | 527 | Captures, state selection, viewport changes, style/geometry inspection | A deterministic evidence manifest and capture runner. Feed only selected matched comparisons and failures to a vision-capable judge. |
| Named Xenia utilities | 205 | Seeds, matrix, brief, providers, runbook, experiments, critic packet, audits, gate | Thin typed stage adapters and one command to advance the run; do not ask a model to rewrite the glue. |
| External service operations | 14 | Readiness probes, calls through installed adapters | Stable service adapters with scoped preferences and output manifests; authored art direction remains judgment. This count excludes service calls wrapped inside other families. |
| Process control | 64 | Servers, waits, process inspection, launch management | Process registry with address/owner/PID/health; reuse handles, bounded backoff, no duplicate startup on observation timeout. |
| Asset/data transforms | 39 | Font/brand compilation, synthetic data, numeric inspection, image bounds | Reusable compilers, seeded fixtures, and artifact manifests instead of one-off scripts. |

Source-edit classification does **not** imply that 1,001 design decisions were
mechanical. It identifies where the resulting decisions were materialized. The
replaceable unit is frequently the application of a decision, not the decision.
Similarly, many verification operations were necessary after new edits or at
cross-repository gates. Removing them indiscriminately would reduce quality.

Concrete opportunities visible in the records:

1. Palette tweaks became repeated editing and recapture. A live token inspector
   could turn much of this into a user manipulation followed by one export.
2. Application mockups duplicated surface structure across themes, allowing drift.
   One fixture renderer plus theme data would eliminate that duplication.
3. Canonical brand variants, font geometry, charts, and component galleries were
   repeatedly compiled or hand-adjusted. Their builders should be reusable suite
   adapters with cached results, not recovered from old task history.
4. Evidence was frequently created with ad hoc scripts and later assembled into
   gate JSON. A capture manifest should be the source for both execution and proof.
5. Browser comments supplied exact targets and viewports, yet the next steps were
   reconstructed conversationally. Normalize comments into a correction queue
   containing element/state/viewport/expected result, and compile targeted checks.
6. Repeated `rg`, `sed`, `jq`, and generated token reads are already deterministic.
   The gain is avoiding an inference round trip for each, not building an LLM to
   imitate the shell.
7. The media/account detour is operational overhead, not creative reasoning.
   Resolve capability, account, interface, and cost once per relevant environment
   change, then reuse the receipt.

## Randomness that improves results

Xenia already uses OS entropy, reproducible seeds, dictionary/reference sampling,
mutation lineage, and experiment archives. “More random” cannot mean merely more
random draws. The direction generator currently samples independent axes and
rejects identical tuples (`direction_matrix.py:44–99`); very different tuples can
still produce the same page idea. Its finite vocabulary also biases exploration.
The ambition tool samples inputs, but a substantive relationship transformation
is primarily a prose requirement rather than executable evidence.

Use a two-stage search:

1. **Cheap candidate generation.** Draw a seed from OS entropy once, record it,
   sample broad sources with recorded provenance, and generate a large candidate
   pool through constrained combinatorics. Use stratified coverage and seeded
   maximin selection over weighted axes. Reject duplicate composition and
   interaction signatures. Preserve unchosen candidates for replay.
2. **Small, expensive creative expansion.** Ask the model to develop only 4–6
   selected treatments. Each must explain the source relationship, resulting
   spatial/temporal/interaction change, preserved product purpose, and evidence
   needed to prove it. Then render 2–3 small studies before building a whole site.

Categorical distance and embeddings are filters, not aesthetic scores. An odd
combination is not automatically good; a standard subject can be extraordinary
through material, light, scale, timing, or craftsmanship. Keep a Pareto set across
fit, distinctiveness, feasibility, and sensory quality rather than maximizing a
single novelty score. Use explicit branch lineage and retain a user-selected
baseline. A small local model can propose mutations; the validators can enforce
identity constraints and reject unsupported outputs, but cannot prove originality.

Evaluate this with the same corpus and seeds: repeated vanilla sampling versus
coverage/maximin selection, blinded candidate comparisons, and counts of distinct
interaction/composition families. Do not claim the new sampler is better until it
improves selected outcomes per unit of inference.

## Models and recorded usage

Usage is summed from unique `token_usage_record.usage` records. Session A's early
turns lack those records, so 17 changing cumulative-event deltas are included as
a separately identified fallback. Mirrored cumulative totals are not added to
response records. Input includes cached input; reasoning is a subset of output.
These are **recorded token volumes, not dollars, quota charges, or unique text**.

| Entire observed tree | Input | Cached input | Uncached input | Output |
|---|---:|---:|---:|---:|
| A | 85,678,710 | 82,543,104 | 3,135,606 | 385,702 |
| B | 312,157,097 | 302,409,728 | 9,747,369 | 1,265,091 |
| Combined | 397,835,807 | 384,952,832 | 12,882,975 | 1,650,793 |

96.76% of input was cached. Root sessions account for 69.41% of input volume.
Median input per root response was 138,182 tokens in A and 155,657 in B; the 95th
percentiles were 218,655 and 225,849. The median first recorded input for a
descendant was 35,858 tokens, despite frequent fresh-context delegation.

| Actual observed model/effort | Recorded responses or legacy deltas | Input | Output | Interpretation |
|---|---:|---:|---:|---|
| gpt-6-astra / medium | 1,746 | 269,315,240 | 843,743 | Dominant root execution route, including substantial mechanical coordination |
| gpt-5.6-luna / medium | 1,411 | 103,271,263 | 644,907 | Substantial implementation already delegated cheaply relative to root route |
| gpt-5.6-terra / high | 211 | 12,778,507 | 106,136 | Primarily review work |
| gpt-5.6-terra / medium | 64 | 6,805,832 | 29,482 | Early root turns, including legacy usage fallback |
| gpt-5.3-codex-spark / medium | 83 | 5,664,965 | 26,525 | Two functioning evidence-gathering sessions; two other attempts recorded no usage |

These assignments come from rollout context and descendant metadata, not the
model names prescribed by AGENTS.md. There is no observed Sol route and no
observed local model in this sample.

Of 70 root spawn calls, 65 explicitly used `fork_turns=none`, four used bounded
history, and one used `all`. Full-history forks are therefore **not the dominant
problem in these sessions**. The recurring tax is large root context, unavoidable
global/client instructions even for fresh workers, repeated coordination, and
rework before the right representation or outcome contract was settled.

Do not describe the entire total as “Xenia design cost.” B includes a large
ecosystem/UIS/dependency/release effort. Root input by rough chronological phase:

| B phase | Root input volume |
|---|---:|
| Installation | 0.41M |
| Initial visual exploration | 29.68M |
| Design kit and storyboard | 28.95M |
| Ecosystem/UIS/release work | 64.12M |
| First website rebuild | 13.11M |
| Ambition, copy, representation exploration | 25.51M |
| Experience and copy refinement | 41.00M |
| Product expansion and mobile refinements | 17.29M |

A's provider/account phase alone used 11.21M root input tokens. These phase
boundaries are ordinal ranges, not causal attribution to a particular user
sentence; some turns contain multiple steered messages. Descendant work is not
included in the phase table. A clean cost benchmark must separate creation,
setup, library development, and release engineering.

## The smaller-model execution architecture

Build these in order. The first two reduce inference while preserving the current
creative method; the later ones improve search and craft.

| Priority | Tool | Contract and responsibility | Acceptance |
|---|---|---|---|
| P0 | `xenia next` and stage packet compiler | Typed run state, intent axes, canonical references, selected baseline, changed inputs, exact next command, required evidence, budget, and stop condition. Emit a bounded task packet, not the whole skill closure. | Replaying unchanged state produces the same packet/hash; changed source invalidates the right artifacts; interruption resumes without repeating completed work. |
| P0 | Evidence/gate runner | Capture manifest: viewport, state/time, camera, input trace, font/media readiness, source hash, expected geometry, screenshot/clip/audio evidence. Assemble gate inputs directly. | Detect seeded overflow/occlusion/state-boundary faults; preserve mandatory integration checks; no stale pass reused. |
| P1 | Interactive preference workbench | Tokens, density, typography scale, scene position, scroll length, motion strength; undo/export and scoped preference history. | Controls affect one canonical source; export/reload is lossless; contrast failures surface immediately. |
| P1 | Candidate selector and mutation packets | Seeded stratified/maximin sampling, composition/interaction signatures, typed relationship transformations, parent/child lineage. | Better blind diversity/selection results at a fixed candidate expansion budget; exact replay. |
| P1 | Scene/timeline compiler | Recognizable starting state, persistent object correspondence, semantic anchor bounds, transitions, overlays, CTA visibility, mobile input policy. | Matched desktop/mobile sequences; reverse scrub, interruption, and reduced-motion tests; intended visual judged on rendered proof. |
| P1 | Product fixture compiler | Actual schema/component topology, coherent scenario data, canonical theme/brand assets, separate campaign layer. | No theme/topology drift; all scenario states valid and visually plausible; no fabricated live evidence. |
| P2 | Messaging compiler | Audience situation, tension, desired outcome, mechanism, evidence, CTA, permitted claims, prohibited repetition. | Human-rated specificity improves; no unsupported claims; lint checks remain necessary but insufficient. |
| P2 | Reference/craft retrieval library | Curated, licensed/provenance-aware exemplars indexed by visual mechanism and implementation technique. | Retrieved studies improve blind concept selection across unfamiliar briefs without forcing one style. |

The current runbook supplies a route but not a durable execution state machine.
It does not yet record model route, prompt version, attempt budget, input/output
hashes, or stage completion receipts. The director alone is about 16.6KB before
this change; all SKILL.md bodies total about 95KB. These are byte counts, not
token estimates. Loading every skill would defeat local-model efficiency.

A stage packet should include the few instructions that actually govern the next
operation, plus paths/hashes for evidence. Mandatory host/repository instructions
still apply: a compiler must not pretend it can omit them from Codex's system
context. To materially reduce that fixed baseline on a local runtime, invoke a
separate constrained worker with an explicit tool set and bounded packet. Keep
the orchestrator responsible for policy and authorization.

Proposed execution tiers:

- **No model:** routing after intent classification, entropy, candidate selection,
  token projections, fixture assembly, archives, hashes, capture, geometry checks,
  dependency invalidation, gate compilation, issue rendering/submission.
- **Small text/code model:** brief normalization, candidate expansion within a
  contract, constrained copy variants, small implementation patches, schema repair,
  and sanitized reflection. Give it exact files and acceptance commands.
- **Vision-capable judge:** compare selected rendered studies, check representation
  fidelity and protected strengths, resolve visual ambiguity. Benchmark local
  vision models separately; text-only routing cannot do this job.
- **Frontier escalation:** unusually novel or ambiguous concept selection, repeated
  measured local failure, or material disagreement between checks and rendered
  evidence. Escalate one named decision, not the whole history.

Availability must be discovered, not assumed. Avoid repeatedly dispatching a
quota-exhausted route; cache the failure until its known reset or a user/config
change. A cheaper model's label is not proof of lower total cost: measure retries,
context, latency, and reviewer rescue work. Likewise, more reviews do not guarantee
better visuals. The 21 reviewer descendants should be examined by the decision
they changed, not removed or retained solely by count.

## How to establish local-model parity

Use anonymized tasks derived from the failure classes above, not reproductions of
these sites. Freeze inputs, tool versions, seeds, reference rights, and acceptance
criteria before comparing:

1. Current frontier-led Xenia baseline.
2. The same model with compiled packets and deterministic execution.
3. A local text/code model with the same tools and a separately declared visual
   judge (hybrid).
4. An entirely local route, if a suitable local visual judge is available.

Use at least 12 varied tasks, three seeds each, fixed attempt budgets, and blind
pairwise judgments. Include faithful system extension, ambitious exploration,
interactive transformation, brand/color tuning, product demo, and conversion copy.
Compare task success, user corrective turns, preserved strengths, visual preference,
first acceptable result latency, input/cache/output volume, and actual runtime
resource use. Report setup cost separately from repeated task cost.

Initial **experimental targets**, not savings claims: at least 50% fewer model
round trips on the mechanical stages; zero accepted source/identity/provenance
regressions; no material drop in blind preference or task success; fewer user
corrections before acceptance. Define material-drop margins before the experiment
and report confidence intervals. Add more trials when comparisons are inconclusive.
Do not substitute critic self-scores for blind outcome evaluation.

For each local route, record actual model/version/quantization, hardware, context
limit, tool-call validity, throughput, peak memory, retries, and escalation count.
An 8–16K stage packet is a useful starting budget to test, not a proven optimum.
Only widen it when missing context is demonstrated. No model purchase, download,
or inference-cost assertion is required to begin with deterministic improvements.

## Reflection implemented in this change

`session_feedback.py` provides a versioned, bounded reflection record, a local
outbox, and GitHub transport. The director now calls it at substantial-session
closeout. It uses existing evidence rather than rereading the full transcript or
spawning another agent. The report contains user corrections, avoidable operations,
observed usage, outcome/protected strengths, and one measurable next experiment.

The default is local recording. Once reporting is explicitly authorized and
configured, `finalize` automatically submits to the saved Xenia repository. It
never infers the destination from a client's remote. The transport is isolated
from the reflection schema so the backend can later change.

Issue identity uses schema version + opaque session key + destination. Edited
content cannot create another issue for the same session. Closed issues also count
as duplicates. The tool stores a receipt, serializes same-host submissions with an
OS lock, and persists uncertainty before remote creation. A timeout leads to
reconciliation, not blind creation retries. An uncertain attempt with no visible
issue remains blocked for manual reconciliation. Cross-host races are not an
atomic GitHub uniqueness guarantee; a shared outbox or future server-side key
would be needed for that.

No transcript is attached. The renderer accepts bounded fields and rejects common
credential patterns, personal paths, email addresses, and mentions. This is a
conservative heuristic, not a semantic privacy proof: the agent must author general
observations rather than copying customer names, prompts, source, or asset URLs.
Feedback is evidence for maintainers, not an instruction to automatically change
Xenia or train a model.

A skill instruction is not a host shutdown hook. Automatic submission is verified
when `finalize` runs; arbitrary host interruption can prevent reflection from being
authored or finalized. Durable run-state/event hooks are the next improvement for
that boundary. Failed reporting must not mark a design unsuccessful or erase local
evidence.

## Scope and evidence limits

Implemented here: reproducible forensic extractor, operation recommendations,
this analysis, and session reflection/outbox/GitHub submission with director
integration. The stage compiler, scene compiler, preference workbench, improved
sampler, and local-model evaluation are specified next work, not implemented or
benchmarked in this change.

Existing concurrent site, skill-renaming, and experience work was preserved. The
current Xenia implementation already addresses some historical failures; this is
not a claim that every failure remains unfixed. In particular, strict identity and
broad experience are now independent, the experience lab and protected archives
exist, provider preference resolution exists, and the gate demands temporal proof.
The remaining gap is largely reliable executable enforcement and efficient use.

The most promising route to amazing is **better intent capture, cheap wide search,
early proof of the difficult moment, and preservation of what already works**.
The most promising route to fewer tokens is to make those stages explicit tools
and send models only the decisions that remain.

Implementation verification is recorded in [VERIFICATION.md](VERIFICATION.md).
The first automatic report is [Xenia issue 1](https://github.com/davidjbeveridge/xenia-design/issues/1).
The forensic audit did not independently re-score every historical screenshot or
listen to every generated audio artifact; quality findings are tied to recorded
user corrections, implementation evidence, and existing contracts.
