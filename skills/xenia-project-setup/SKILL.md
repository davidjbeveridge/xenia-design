---
name: xenia-project-setup
description: Guide tool onboarding, safe project bootstrap, adoption and setup health checks for the visual design suite. Use to choose providers and production tools or configure a project's design workflow; setup is not rendered or live proof.
license: MIT
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: infrastructure
---

# Xenia Design Project Setup

Use the standard-library helper in `scripts/setup_tool.py` to inspect an existing project, create a minimal project scaffold, or check setup health. Inspect before asking questions. Recommend defaults and defer uncertain decisions; there is no questionnaire requirement.

## Tool onboarding: once per environment

Read `../xenia-media-router/SKILL.md`. Retrieve current preferences before recommending changes. Discover available built-in skills, MCP capabilities, CLIs, authenticated browser services, editable-output tools and local renderers. The helper checks known executables only; it cannot enumerate the host's skills/MCPs or prove account access. Inspect those through the host's supported discovery tools and the chosen capability's own instructions.

Offer a small recommended stack with reasons: task fit and output quality, editable formats, privacy, existing subscriptions, separate API billing, hardware/setup burden and fallback behavior. Ask only unresolved consequential choices; do not make the user choose agent models. A provider preference and its interface are separate: a service may offer capabilities its CLI does not.

Persist image/video/music preferences with the router. Store other user-wide production-tool choices and constraints in `$XDG_CONFIG_HOME/xenia-design/environment.json` (or `~/.config/xenia-design/environment.json`) only after agreement to remember them. The router reads the legacy `visual-design-skills/providers.json` location when the new file is absent and never rewrites it. Preserve unrelated fields. Use `schema_version: 1`, `tools` records with `id`, `class`, `media`, `installed`, `authenticated`, `tested`, `checked_at` and non-secret `evidence`; add `constraints` for privacy/spend/approval choices. Unknown is a valid value; no boolean status implies another. Never save passwords, tokens, cookie paths/content or secret-bearing command output. Reverify stale readiness before use.

Install only selected missing tools within the task's authority, using their installer skill/docs. Leave identity/MFA to the user. Preview large downloads, paid subscriptions and separately billed APIs rather than silently adding them. Verify without spending where possible; a generation test needs a concrete brief and applicable cost authorization. Present remaining activation steps distinctly from completed installation.

## Project bootstrap: only decisions that matter

Read existing `DESIGN_PROJECT.md`, `.visual-design/project.json`, `VISUAL_DESIGN_SYSTEM.md`, brand guides, templates and relevant project instructions before proposing a structure. Inspect supplied references narrowly, not the user's unrelated filesystem.

Guide these decisions progressively; propose what the evidence supports and label inferences:

- Purpose: artifact, campaign, reusable system, or existing-system extension; audience and intended outcome.
- Identity: preserve, evolve, or explore; canonical source and who selects a new durable direction.
- Scope: selected media and artifact families; editable delivery formats and destination tools.
- Ambition: everyday production or showcase exploration; constraints on time and iteration.
- Production: accessibility, rights, ownership, rendering/export checks and delivery destinations.
- Authority: privacy/upload restrictions, spend limits, approval checkpoints and publishing permissions.

Create the lightweight contract with `init` only after project/name/purpose are known. Fill its structured decisions through normal reviewed file edits; retain open/deferred choices until they become relevant. Put canonical decisions in `.visual-design/project.json`; `DESIGN_PROJECT.md` is a readable pointer and workflow entrypoint, not a competing copy. Reference source documents rather than duplicating brand tokens. Project provider overrides belong in `.visual-design/providers.json`; otherwise inherit user preferences.

Adopt an existing system automatically. Detect custom entrypoints from the project contract or existing instructions; the helper's fixed-name discovery is only a starting point. Preserve existing sources and identify contradictions for resolution. Create the full multimodal package only when requested; read `../xenia-multimodal-system/SKILL.md` and its package contract first. Do not mistake shared identity rules for product UX/component ownership.

## First output and check/repair

When adopting a custom entrypoint found in project instructions, pass `--canonical-system` with its verified project-relative path during `init`. Do not leave the canonical pointer empty because `VISUAL_DESIGN_SYSTEM.md` is absent.

After setup, offer or perform the authorized first representative artifact through `xenia-design-director` Create/Extend mode. Preserve editable source, rendered/listened evidence, provider/tool used, actual checks and any blockers. For reusable systems, demonstrate cross-media consistency and forward-test a new artifact from the saved entrypoint. A one-artifact tool test alone is not full cross-media release proof.

For check requests, run `check` and inspect only relevant saved tools and references. Reverify providers without generation where possible; for a full system run its validator, and use `--release` only when assessing release readiness. Check missing assets, template drift, stale tool evidence and conflicting instructions using the canonical registries. Automated setup checks establish structure only, not aesthetic or production quality.

For repairs, show the proposed changes and affected artifacts, preserve customizations and save a recoverable backup before replacement. Apply only authorized repairs; do not reset preferences, reinstall tools, synchronize or publish merely because a check found an issue. After a shared token/template repair, verify representative dependent outputs. Keep the original source repository/project system intact unless retirement is explicitly requested.

## Commands

```bash
python skills/xenia-project-setup/scripts/setup_tool.py inspect /path/to/project
python skills/xenia-project-setup/scripts/setup_tool.py init /path/to/project --name "Artifact name" --purpose artifact
python skills/xenia-project-setup/scripts/setup_tool.py init /path/to/project --name "Existing brand" --purpose extension --canonical-system BRAND.md
python skills/xenia-project-setup/scripts/setup_tool.py check /path/to/project
```

`inspect` is read-only and reports likely entrypoints/manifests, preferences, canonical `VISUAL_DESIGN_SYSTEM.md`, and known executable availability. It never reads secrets. `init` writes only `.visual-design/project.json` and `DESIGN_PROJECT.md`, never overwrites existing files, and is safe to rerun. `check` is read-only machine-readable health evidence.

The project profile separates user-wide tool setup from project bootstrap. Keep preference, availability, authentication, and test status independent. Record choices as `confirmed`, `deferred`, or `open`; default privacy, spend, and publication gates to unapproved/unknown. A first-artifact smoke test needs suitable authentication and explicit cost approval; this skill never generates automatically.

Adopt an existing `VISUAL_DESIGN_SYSTEM.md` and canonical assets; do not replace them. For media preferences, route to `xenia-media-router`. For a complete visual system, optionally route to `xenia-multimodal-system`. Setup evidence does not claim rendered, production, or live readiness.

## Discovery is not tool setup

For an incomplete audience, positioning, message, or brand brief, the design director routes to `xenia-discovery` and relevant research/naming specialists after setup. Do not turn environment onboarding into a brand questionnaire or replace the project's canonical identity. Capture operating mode and decision authority in the existing project contract only when agreed. One component or setup-only request does not require a full brand package.
