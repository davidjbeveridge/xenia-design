# UI smell repair catalog

Use each row as a contextual diagnostic, not a style prohibition.

| ID | Detect | Repair | Preserve when justified |
|---|---|---|---|
| S1 ornamental eyebrows | Repeated uppercase monospaced pre-heading labels, serial-like prefixes, decorative system metadata. Inspect heading hierarchy and screen reader order. | Remove redundant labels; merge necessary context into the heading or real metadata. | Actual codes, terminal output, meaningful chapter numbers, editorial taxonomy. |
| S2 implementation leakage | Visible build/framework claims, internal field names, architecture and queue jargon, text lifted from developer instructions. Check actual strings and translation keys. | Express the user's outcome and next action; remove internal narration or translate technical status. | Meaningful privacy assurances, technical tools, compliance disclosures, real progress and recovery. |
| S3 artificial telemetry | Status chips on invariant states, animated dots, unfounded claims of live/verified/synced status. Inspect data and transitions, not color alone. | Remove invariant labels; bind necessary states to actual data; animate only when useful for a real process. | True connection, verification, loading, failure and other useful statuses; accessible text alternatives. |
| S4 default palette | Unexplained violet/indigo, hazy multi-color backgrounds, formulaic gradients. Compare actual tokens and brand references. | Use existing brand palette or a domain-appropriate accent; simplify decorative effects where they compete with content. | Brand colors, meaningful data encodings, purposeful immersive art direction. |
| S5 container excess | Notched or tabbed cards with no function, nested bordered panels, repeated equal-weight tiles. Inspect DOM, visual hierarchy and responsive behavior. | Flatten gratuitous nesting, distinguish primary workspace from secondary information, group with spacing or dividers. | Real item boundaries, comparison grids, interactive cards and established design-system grouping. |
| S6 ornamental icons | Emoji or unrelated icons repeated across titles, controls and navigation; inconsistent weights. | Remove redundant ornament or choose the existing coherent icon family; preserve labels and accessible names. | Expressive consumer contexts, user content, recognizable semantic icons and intentional brand marks. |
| S7 empty promotion | Generic benefit claims, inflated verbs, slogan stacks, instructions that repeat controls, disabled labels disguising instructions. | State the concrete capability; use action-specific labels and helpful adjacent guidance only when needed. Never invent proof. | Verified claims, useful onboarding, distinct brand voice and necessary instructions. |
| S8 derivative restraint | Unmotivated cream backgrounds, editorial serif plus monospace, muted earth accents and decorative slash motifs as a replacement template. | Return to task, context, audience and selected identity; choose typography, palette and composition independently. | The same palette or typography when genuinely appropriate, including editorial and heritage brands. |

## Review questions

- What does this element enable, communicate, or contribute to the chosen identity?
- Is the state real and useful? Is the label understandable without knowing the implementation?
- Is visual prominence proportional to importance? Does the decoration compete with the task?
- Would removing it lose meaningful information, accessibility, personality, or functionality?

A source hit alone does not establish a defect. Structural nesting, semantic leakage, state truth and second-order aesthetic convergence need rendered and contextual judgment. Do not infer AI authorship.

Inspired by birep's [LLM UI Smells](https://gist.github.com/birep/bb865b2799d3f86d55fde62d7911afbb); independently expressed and adapted to Xenia's workflow.
