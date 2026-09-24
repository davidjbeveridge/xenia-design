---
name: xenia-multimodal-system
description: Create a project-embedded visual identity and collateral system across media such as print, documents, slides, web, email, social, and motion. Use for brand-led artifact systems, not product UX or UI component design systems.
metadata:
  short-description: Build a cross-medium collateral system
---

# Xenia Multimodal Visual Design System

Create a durable, project-local visual design system for **collateral**: the visual identity and production grammar that makes a family of artifacts recognizably one brand across media. It is not a product UX design system. Do not turn this into a catalog of application controls, interaction states, or product behavior unless those are explicitly in scope elsewhere.

The finished system lives inside the target project, is readable from disk without a running app, has a root Markdown entrypoint for every agent, and includes a project-level collateral harness that routes recurring artifact work through the system.

## Shared suite integration

This is the **systemize/extend specialist**, not a second end-to-end director. For tool onboarding or a lightweight project contract, use `xenia-project-setup` when available. Read an existing project entrypoint before making work; adopt its approved identity, templates and asset ownership rather than bootstrapping a competing system. Do not create a full system for an isolated artifact unless requested.

Use the suite's shared skills for overlapping work: `xenia-direction-explorer` for divergent directions, `xenia-ambition-amplifier` for showcase treatments, `xenia-brief-forge` for the executable brief, and `xenia-critic-loop` for bounded rendered critique. Read each selected skill before use. Use `xenia-media-router` before any image/video/music generation and the corresponding enrichment skill for asset direction. Keep provider preferences outside brand tokens; selection is not spending or publishing authority.

Preserve this skill's stronger cross-medium contracts: show candidate identities in at least two relevant contexts, require brand selection unless specifically delegated, maintain canonical assets, and apply the quality gates for every selected modality. Browser screenshots alone cannot prove slide/document/print/audio production correctness. Use real exports, playback or medium-specific evidence with the matching production skill. Compile artifact checks through `xenia-production-gate`, then run this package's structural/release validator for system readiness. Neither substitutes for the other.

Promote approved artifact treatments into reusable templates deliberately. Recheck other affected modalities after shared token or asset changes. A fresh artifact built only from the saved entrypoint and harness is the forward test of repeatability; do not claim that passing scaffold validation proves it.

## Start with the real brief

Before designing, inspect the project, current public surfaces, existing collateral, approved assets, and any supplied references. Separate these facts:

- business, audience, and message constraints;
- visual preferences, references, and explicit dislikes;
- required collateral types, audiences, ownership, formats, and production constraints; and
- confirmed facts versus useful inferences or unverified source material.

Read [the package contract](references/project-package.md) before creating files. Read [quality gates](references/quality-gates.md) before approving an artifact. If the request includes automation or agent configuration, also read [the harness contract](references/collateral-harness.md).

Do not invent a logo, founder portrait, claims, licenses, or a visual direction from generic taste. Keep source, ownership, and replacement instructions for every canonical asset.

## Establish or confirm a direction

When a durable visual system is requested but no direction is selected, develop a set of materially distinct, high-fidelity directions before systemizing it. Honor the requested count; otherwise show a manageable, materially different visual shortlist sized to the decision. Each direction must be shown in at least two relevant collateral contexts; palette swatches and mood words alone are not directions.

Capture selection in the decision record. Preserve the selected traits, explicit exclusions, and the reason for the choice. Do not average several directions into a safe, generic blend. If the user already selected or explicitly supplied a direction, document that decision and proceed.

Pause for selection when it would materially determine the result. A request for “world-class” work is a quality bar, not permission to silently choose the brand.

## Build the system, not isolated samples

Use the selected direction to produce the project package described in [the contract](references/project-package.md). At minimum it must contain:

- canonical visual foundations and asset registry;
- a cross-medium visual grammar—type, color roles, layout, imagery, graphics, data visuals, and motion where relevant;
- a collateral architecture that distinguishes owned material from client- or campaign-specific templates;
- editable source templates plus rendered representative examples for every selected modality;
- production, accessibility, rights, approval, and change rules;
- a manifest that tells agents which source is authoritative; and
- `VISUAL_DESIGN_SYSTEM.md` in the project root, which is the static agent entrypoint.

Use the bootstrapper once the target project and system name are known:

```bash
python3 scripts/bootstrap_project_system.py /absolute/path/to/project --system-name "Name Visual Design System" --brand-name "Name" --routes documents,slides,email-social
```

It creates a safe draft structure only. Replace every bracketed draft value with project-specific decisions and real artifacts. Add `--wire-existing-agent-files` only when it is appropriate to add idempotent references to existing `AGENTS.md`, `CLAUDE.md`, Cursor rules, or other supported agent guidance; never overwrite user-owned instructions.

Keep all canonical values in one place. Formats may have documented overrides, but no artifact may silently fork the system. A chart palette, for example, must be a constrained semantic extension of the identity, not a new brand palette.

## Install the project-local collateral harness

The bootstrapper creates `.visual-design-system/agent-harness/SKILL.md` and only the requested route playbooks. Fill them with the system’s actual paths, approved templates, and production rules. The harness must give agents quick, narrow routes for the collateral the project needs—for example a deck, one-pager, report, proposal, email, social asset, web graphic, print piece, chart/diagram, video/motion piece, or native workspace template.

The shortcut is routing, not a second visual system: each playbook reads the root entrypoint and the minimum relevant system modules; reuses the canonical assets and templates; records the source and export; and runs format-specific QA. See [the harness contract](references/collateral-harness.md).

## Prove quality in the media that matters

Render and inspect every representative output. Source review or a successful build is not visual proof. Check the actual medium for type hierarchy, crop, safe areas, collisions, contrast, responsive behavior, export settings, accessibility, and asset rights. Build contact sheets or side-by-side comparisons when that makes cross-format drift visible.

Run the structural validator during development and the release check before handoff:

```bash
python3 scripts/validate_project_system.py /absolute/path/to/project
python3 scripts/validate_project_system.py /absolute/path/to/project --release
```

For a complex or high-stakes system, obtain an independent visual audit and a forward test: a fresh agent should create one new collateral item from only `VISUAL_DESIGN_SYSTEM.md` and the harness. Fix observed drift in the shared rules, not only in the sample that exposed it.

## Completion standard

Call the work complete only when the entrypoint, manifest, system modules, asset registry, selected-modality templates, rendered evidence, harness playbooks, and production governance all agree. Explain what was actually rendered and validated; distinguish a reusable template from a live campaign, deployed site, or connected third-party workspace.

## Shared four-stage workflow

Use the director's Discover -> Design -> Deliver -> Feedback sequence and selected Studio/Autopilot mode. `xenia-discovery`, `xenia-design-research`, and `xenia-naming` establish incomplete brand facts and decisions without replacing supplied identity. Use `xenia-iconography` for coherent actual-size vector families. Respect explicitly requested counts and proportionate visual shortlists rather than imposing a fixed number of full identities. Require selection/delegation before adopting a durable identity. Labeled concept placeholders are not finished cross-media assets. Verify each actual medium, preserve canonical ownership, and recheck dependent artifacts after shared changes.
