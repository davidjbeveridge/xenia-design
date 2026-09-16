# Collateral harness contract

The project-local meta skill lives at `.visual-design-system/agent-harness/SKILL.md`. It is a fast routing layer for making new collateral on brand; it must not duplicate or contradict the system.

When the unified suite is available, share its xenia-media-router, creative skills and production gates. The director selects Extend mode and consumes this harness; the harness must not start another director loop. Read only the relevant production skill for the requested medium. Existing deployed harnesses are preserved during adoption; preview a narrow routing update rather than regenerating their customized playbooks.

## Required behavior

Every shortcut must:

1. Read `VISUAL_DESIGN_SYSTEM.md`, `MANIFEST.json`, and the playbook for the requested artifact.
2. Confirm the request falls within an approved modality and template family; otherwise extend the system deliberately before producing a new visual language.
3. Use canonical tokens and registered assets, then start from the closest editable template.
4. Preserve the required editable source and create a rendered/exported proof when the modality has one.
5. Run the shared and modality-specific checks, write a project-relative QA record, then add/update the artifact record in the manifest.
6. State what is a template, local draft, rendered proof, live integration, or published artifact.

## Suggested fast routes

Install only the routes that the project actually supports. Typical routes are:

- `deck` or `slide` — presentation story, master/layout, chart/diagram rules, render review.
- `one-pager`, `brief`, `proposal`, `report`, `case-study`, or `document` — document master, page grammar, print/export review.
- `email` or `newsletter` — HTML/template constraints, fallback, client preview.
- `social`, `event`, or `web-graphic` — aspect ratio, crop-safe zones, caption/alt-text handoff.
- `print` — trim/bleed/safe area, production source and proof.
- `chart` or `diagram` — semantic visual contract, data provenance, labels/non-color cues.
- `motion` or `video` — storyboard, safe zones, captions and actual-render review.
- `native-workspace` — project-approved Notion, Airtable, or equivalent templates without creating live systems unless separately authorized.

Each playbook should name its exact system modules, approved source templates, output directory, checks, and handoff state. `MANIFEST.json` must map every approved route to its selected modalities in `route_modalities`; an artifact may use only a route that covers its modality, and every route/modality mapping needs a representative source, rendered proof, and QA record before release. It is allowed to say “not yet supported”; inventing a bespoke style is not an acceptable shortcut.

## Agent-file pointers

`VISUAL_DESIGN_SYSTEM.md` is the universal pointer. The bootstrapper can append an idempotent marked reference to existing `AGENTS.md`, `CLAUDE.md`, or Cursor instructions. It never overwrites their contents. Add a thin agent-native adapter only when the project already uses that agent’s local skill convention; keep it as a pointer to the canonical harness.
