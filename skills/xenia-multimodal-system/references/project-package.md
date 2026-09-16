# Project package contract

The generated package belongs in the target project. Its default shape is below; retain the responsibilities even when a project needs a different directory name.

```text
project/
├── VISUAL_DESIGN_SYSTEM.md                 # Static agent entrypoint
└── .visual-design-system/
    ├── MANIFEST.json                       # Machine-readable routing and status
    ├── 01-brief-and-decisions.md           # Evidence, directions, selection, exclusions
    ├── 02-identity-foundations.md          # Tokens, type, assets, replacement ownership
    ├── 03-visual-language.md               # Layout, composition, component grammar
    ├── 04-voice-and-messaging.md           # Optional visual-copy coordination
    ├── 05-imagery-illustration-motion.md   # Image, illustration, motion, rights rules
    ├── 06-collateral-architecture.md       # Required media and template families
    ├── 07-production-specs.md              # Accessibility, export, approvals, release
    ├── assets/{canonical,source,exports}/
    ├── templates/<modality>/                # Editable source templates
    ├── examples/<modality>/                 # Rendered approved references
    ├── qa/{visual-preflight.md,contact-sheets/}
    └── agent-harness/
        ├── SKILL.md
        ├── checks.md
        └── playbooks/
```

The folder is a visual-design-system source of truth. It should not be a duplicate website style sheet, nor a dumping ground for every design file in the project.

## Minimum content by responsibility

### Decision and brief

Record the design inputs, source references, intended audiences, mandatory formats, confirmed direction, selected and rejected qualities, decisions still open, and approved scope. Mark any inference as inference. If a user needs a review before selection, the state remains `direction_review`, not `ready`.

### Foundations

Make color roles, type roles, spacing or grid, layout primitives, visual motifs, and image treatment concrete enough to reproduce. Use named tokens and a machine-readable token section or file when the system will feed more than one medium. Canonical logos, portraits, icons, illustrations, and licensed media need a single stable path and a replacement/rights record.

### Cross-medium grammar

Explain what stays invariant and what changes by medium. Avoid a web-only design masquerading as a brand system. Define how hierarchy, white space, rules, imagery, information density, data charts, diagrams, and motion translate across the selected formats. Use examples or storyboard/contact-sheet references, not prose alone.

### Artifact families

For every selected modality, provide at least one editable source template and one rendered reference example. A template record needs purpose, intended audience, source path, output path, dimensions or page size, safe area/bleed when applicable, and the QA that approved it. Distinguish firm-owned/canonical assets from client-, campaign-, or engagement-specific shells.

Do not manufacture modalities. Select them based on the actual brief. A full system commonly spans combinations of web/mobile, slides, documents, print, email, social, event, data visualization, motion, and native collaboration tools, but its manifest should accurately describe the chosen scope.

### Governance

State accessibility, production/export, asset rights, naming/versioning, source replacement, approvals, and change rules. A live integration, published website, or legal content needs its own authorization and proof; a local template is not evidence of any of those.

## Manifest convention

`MANIFEST.json` is an index and integrity record, not proof that collateral was created. It should name the selected direction, required modalities, supported harness routes, and a `route_modalities` map that makes each route’s scope explicit, plus source-of-truth modules, canonical assets, and artifact records. Artifact records must include an editable source, rendered preview, a project-relative QA record with completed checks, and state.

Use these states honestly:

- `draft` — structure or work in progress; may contain bracketed placeholders.
- `direction_review` — candidates exist but the user has not selected one.
- `selected` — direction approved; system is being applied.
- `ready` — all selected modalities have required source, preview, and QA evidence.

Never label a system `ready` merely because starter files or a manifest exist.
