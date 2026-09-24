---
name: xenia-copy-polish
description: Performs the final deliberate rewrite of visible interface and marketing copy after the visual structure is stable. Use to replace vague generated prose, sharpen hierarchy, improve CTA specificity, align voice, remove duplication, and make copy fit its actual container. The bundled linter extracts and flags likely problems deterministically; rewriting remains grounded in product facts and is done selectively, not with a blind bulk paraphrase.
license: MIT
compatibility: Python 3.9+ for copy extraction and linting; no third-party packages.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Visual Copy Polish

Generated copy is a draft. Treat every visible string as part of the interface.

## Start only after structure stabilizes

Run this after subtraction and AI-tell review. Rewriting copy before hierarchy settles wastes effort and can preserve sections that should be removed.

Collect visible strings from the rendered product and source. Use the bundled linter as an evidence pass:

```bash
python scripts/lint_copy.py ./src --format json --out copy-lint.json
```

For web work, prefer the runtime copy inventory from `xenia-web-proof`; it reflects what users actually see. Feed its JSON to this linter when practical.

## Protect facts before rewriting

Create a ledger from `assets/copy-ledger.template.csv`. Mark every string as one of:

- `fixed`: legal, compliance, customer quotation, user-generated content, contractual label, or exact product term.
- `factual`: may be rewritten but its claim cannot expand.
- `navigational`: optimize for predictability and findability.
- `instructional`: optimize for successful action and error prevention.
- `persuasive`: optimize for specificity and relevance.
- `decorative`: remove unless it earns its place.

Never invent metrics, customer outcomes, integrations, guarantees, testimonials, scarcity, security claims, or product behavior.

## Rewrite in hierarchy order

1. Page or screen title: name the job, outcome, or object precisely.
2. Supporting sentence: add the missing mechanism, constraint, or audience—not another adjective.
3. Primary action: state what happens next.
4. Navigation and controls: use conventional labels unless a domain term is clearer.
5. Section headings: make the sequence tell one coherent story.
6. Body and proof: remove duplication; prefer concrete nouns and verbs.
7. Empty, loading, error, confirmation, and destructive states: explain state and next action.
8. Microcopy: shorten until it fits without losing necessary meaning.

## Editing tests

Every rewritten string should pass:

- **Truth:** supported by product facts.
- **Specificity:** not interchangeable with a nearby product.
- **Function:** appropriate for its UI role.
- **Voice:** sounds like one brand, not several generators.
- **Fit:** works in its container at relevant viewports and localization expansion.
- **Sequence:** does not repeat what adjacent text or imagery already says.
- **Accessibility:** link and button purpose remains clear out of context where required.

Do not force cleverness into navigation, error messages, forms, or critical actions. Do not rewrite protected copy merely to make the voice uniform.

## Deterministic linter boundary

The linter may flag vague terms, weak CTAs, duplicate strings, excessive punctuation, long UI copy, title-case saturation, and other review signals. It must not auto-rewrite copy. A model cannot infer product truth from a phrase list.

## Verify visually

Re-render desktop and narrow layouts. Check wrapping, hierarchy, button widths, orphaned words, truncation, localization risk, and reading rhythm. Copy polish is unfinished until the design still works with the edited text.

## Output

Return:

- Copy inventory or ledger.
- Protected strings and source of truth.
- Before/after copy table for material changes.
- Linter findings resolved or consciously retained.
- Viewports and states rechecked.
- Unresolved claims or missing product facts.

## 3.1: early message strategy, then final visible-copy polish

Discovery establishes audience questions, supported answers, proof, message order, intended outcomes, and voice before layout commitment; it does not run this final polish pass early. At the final pass, discover installed writing skills and project VOICE.md or equivalent canonical guidance and apply them to visible text. Do not replace established voice rules with a parallel style guide.

Use no unnecessary words, not the fewest possible words. Preserve useful explanation, specificity, rhythm, personality, and audience-appropriate technical terms. Remove invented shorthand, unexplained internal codes, unsupported swagger, vague promises, and redundant headings/explanations. Conventional labels usually beat clever names for critical actions. Confirm what happens next and provide contextual later opportunities without pressuring an explicit opt-out. Re-render after every substantive copy change and verify line breaks, fit, and reading order across delivery sizes.
