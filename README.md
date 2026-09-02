# Visual Design Skills Suite

A modular Agent Skills suite for producing distinctive, polished visual work without manually remembering every design technique.

The suite has one broad entry point—`visual-design-director`—and focused leaf skills that can also be invoked directly. The director considers the complete workflow on every substantial visual-design task, loads only the modules that apply, favors deterministic scripts over simulated randomness or unnecessary agent loops, and leaves a technique ledger showing what ran and why.

## What is included

| Skill | Role | Default invocation |
|---|---|---|
| `visual-design-director` | Routes an end-to-end visual-design task | Automatic or explicit |
| `creative-seeds` | Real random or reproducible strings, words, pairings, and matrices | Explicit / called by director |
| `design-direction-explorer` | Generates materially different creative directions | Explicit / called by director |
| `design-brief-forge` | Converts direction + constraints into an executable design contract | Explicit / called by director |
| `visual-critic-loop` | Runs bounded, screenshot-only critique in fresh context | Explicit / called by director |
| `image-design-enrichment` | Adds purposeful generated or sourced imagery | Explicit / called by director |
| `motion-design-enrichment` | Chooses and validates code motion or generated video | Explicit / called by director |
| `design-subtraction` | Removes elements that do not earn their place | Explicit / called by director |
| `ai-tell-audit` | Finds stereotyped AI-design patterns and weak visual defaults | Explicit / called by director |
| `visual-copy-polish` | Performs a deliberate final copy-editing pass | Explicit / called by director |
| `web-visual-proof` | Captures deterministic viewport evidence and DOM/style diagnostics | Explicit / called by director |
| `production-design-gate` | Blocks handoff until functional and visual evidence passes | Explicit / called by director |

## Technique map

| Article technique | Operational skill | Execution model |
|---|---|---|
| External seed strings and random words | `creative-seeds` + `design-direction-explorer` | Deterministic/reproducible local scripts |
| More ambitious prompts | `design-direction-explorer` + `design-brief-forge` | Seeded matrix, then one explicit design contract |
| Positive visual feedback loop | `visual-critic-loop` | One fresh-context vision critic, strictly bounded |
| Image generation | `image-design-enrichment` | Direct image tool only after a deterministic value test |
| Video generation | `motion-design-enrichment` | Direct motion tool only when code motion is insufficient |
| Cut what adds no value | `design-subtraction` | Element ledger and reversible deletion passes |
| Remove AI tells | `ai-tell-audit` | Source/runtime scanners plus visual judgment |
| Rewrite copy by hand | `visual-copy-polish` | Deterministic lint, then selective fact-grounded editing |

Supporting utilities make the workflow auditable: `web-visual-proof` captures browser evidence, while `production-design-gate` compiles objective checks, critic results, and waivers into a release decision. The director's `runbook.py` guarantees that all eight techniques receive an explicit final disposition.

## Deterministic-first boundary

The local tools handle entropy, direction matrices, run records, brief validation, source-pattern scans, copy lint, browser capture, DOM/style inspection, video metadata/contact sheets, and final gate compilation. A model loop is reserved for the one job that needs taste: screenshot-only visual critique. Image or video models are called directly for approved assets rather than wrapped in extra agents.

## Default behavior

Invoke the director and describe the outcome:

```text
$visual-design-director Redesign this onboarding flow so it feels precise, calm, and unmistakably ours. Preserve the existing component library and all current functionality.
```

The director classifies the task, extracts constraints, and selects a route:

- **Greenfield or broad redesign:** divergence → design contract → concept/implementation → critique → enrichment → subtraction → AI-tell cleanup → copy polish → production gate.
- **Extension inside an existing system:** context extraction → constrained design contract → implementation → critique/polish → production gate. Divergence is usually suppressed.
- **Small visual fix:** direct edit → focused proof. It does not force a full design process onto a tiny change.
- **Critique or polish only:** starts from rendered evidence and uses only the applicable finishing modules.

Every substantial run ends with a technique ledger for the eight source techniques: `applied`, `skipped`, or `not-applicable`, with one sentence of evidence or rationale. The director owns design orchestration but can hand implementation to an existing frontend, native-app, slide, document, or visualization skill, then resume critique and verification.

## Direct drill-down

Use a leaf skill when you want one technique in depth:

```text
$design-direction-explorer Give me eight radically different visual directions for this trading workstation.
$visual-critic-loop Critique the current desktop and mobile renders against the supplied references.
$design-subtraction Strip this page to the smallest version that still communicates and converts.
$ai-tell-audit Find every pattern that makes this interface look machine-generated.
```

## Design principles encoded here

1. Diverge before converging when the task permits invention.
2. Preserve an existing product's design language when invention would create inconsistency.
3. Use external entropy; never ask a language model to pretend to be random.
4. Turn taste into an explicit design contract before implementation.
5. Critique rendered output in fresh context, not source code in the implementer's context.
6. Bound every agent loop. Deterministic audits run first; a critic addresses the few decisions requiring taste.
7. Use images and video only when they create value unavailable from simpler code or existing assets.
8. Subtract before declaring polish.
9. Treat “AI tells” as review signals, not automatic failures; evidence and context decide.
10. Rewrite visible copy deliberately from product facts rather than accepting generic generated prose.

## Source and adaptation

This suite is an original operationalization inspired by Anshu Chimala's article, “How to turn your AI into a world-class designer,” published in Lenny's Newsletter on September 1, 2026. It does not reproduce the article. The publicly accessible page exposed the first six techniques and the headings of techniques seven and eight; the latter two skills are practical implementations of those headings rather than a reconstruction of paywalled text.

## Compatibility

The skill folders follow the open Agent Skills structure (`SKILL.md`, optional `scripts/`, `references/`, and `assets/`). They are intended to work in Codex, Claude Code, and other compatible clients. Codex-specific `agents/openai.yaml` files keep the director broadly invocable while preventing leaf skills from all auto-triggering at once.

See [INSTALL.md](INSTALL.md) for installation and [NOTICE.md](NOTICE.md) for attribution.
