---
name: xenia-media-router
description: Resolves provider preferences and capability choices for image, video, and music work without binding a visual-design workflow to a vendor. Use before dispatching media generation, when a user names a provider, or when a project needs repeatable provider selection.
license: MIT
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: infrastructure
---

# Xenia Media Provider Router

Treat media generation as a capability contract. A provider may be a built-in skill, MCP server, CLI, local renderer, or hosted service accessed through a browser. Provider identifiers are opaque strings; this skill does not ship credentials, assume a subscription, or bundle a personal preference.

## Resolution contract

Resolve each medium independently: `image`, `video`, or `music`. An explicit provider requested in the current task wins. Otherwise read the project preference at `.visual-design/providers.json`, then the canonical user preference at `$XDG_CONFIG_HOME/xenia-design/providers.json` or `~/.config/xenia-design/providers.json`; if it is absent, read the legacy `$XDG_CONFIG_HOME/visual-design-skills/providers.json` or `~/.config/visual-design-skills/providers.json` without rewriting it. A missing preference is a promptable state, not permission to silently pick a paid service.

Also consult the project's `.visual-design/project.json` and user-wide `environment.json` beside the user preference file when present for privacy, cost and approval constraints. The helper resolves provider IDs only; it does not enforce these action constraints or certify tool readiness. The current task can choose a different provider but does not silently relax a saved privacy or spending boundary. Ask if the choice conflicts. Never execute commands from any preference record.

Machine output deliberately includes `authorization.generation_authorized: false` and the constraint-source paths. This means resolution grants no authority, not that the user can never authorize generation. The caller must independently establish task authorization and check those constraints; no downstream consumer may treat a preferred provider as permission to spend.

Keep these checks separate:

1. Preference: what the user or project wants.
2. Availability: whether the skill, MCP, CLI, or local executable is present now.
3. Capability: whether it supports the requested medium, format, references, and edits.
4. Billing/auth: whether use is free, subscribed, metered, or needs credentials.

Ask for a missing preference once, save the answer when the user agrees, and reuse it on later runs. If a selected provider is unavailable or lacks a required capability, explain the mismatch and offer alternatives that are actually available in the environment. Do not infer billing from a provider name.

Recommend a default from the verified environment: an existing suitable built-in capability or subscribed service first, then a suitable local tool. Explain capability, quality, privacy, cost and setup tradeoffs briefly. Do not install large models or switch to metered APIs without authorization. Store user-wide preferences outside the repository; use project scope only for project-specific choices. Never store secrets. A request to remember or configure a preference authorizes saving it.

Separate the service from its access interface. A service can support music while its CLI/MCP exposes only images and video. Check another supported interface to the same preferred service before proposing a different provider. For example, Google Flow Music offers music through its browser experience; gflow-cli 0.72.0 documents image/video generation, not standalone music. Recheck installed capabilities rather than treating that version limitation as permanent. Browser access still requires verified account access and follows the browser tool's interaction rules; leave sign-in/MFA to the user.

The helper resolves preferences, not live capabilities. Consume `decisions`: `blocked` preferences must not be dispatched; `requires-verification` still needs current capability, availability, billing and authorization checks before any generation. Missing media are unselected. Reconfirm a blocked preference only after the blocking condition changes; explicit `--status preferred` clears its stale reason, but does not certify runtime readiness. Omitting `--status` preserves the existing status for the same provider.

## CLI

The standard-library helper is `scripts/provider_tool.py`:

```bash
# Read effective choices (project overrides user)
python skills/xenia-media-router/scripts/provider_tool.py resolve --project /path/to/project

# Read one medium or the complete file
python skills/xenia-media-router/scripts/provider_tool.py get image
python skills/xenia-media-router/scripts/provider_tool.py get --all

# Save opaque provider identifiers; unrelated JSON is preserved
python skills/xenia-media-router/scripts/provider_tool.py set image codex.imagegen
python skills/xenia-media-router/scripts/provider_tool.py set video gflow-cli
python skills/xenia-media-router/scripts/provider_tool.py set music music-provider
python skills/xenia-media-router/scripts/provider_tool.py set music music-provider --status unresolved --reason "provider has no standalone music capability" --alternative local.synth
python skills/xenia-media-router/scripts/provider_tool.py set image codex.imagegen --scope project --project /path/to/project
```

`set` writes atomically. User files are created below the XDG config directory (or `~/.config`); project files are created below the supplied project root. Use `--json` for machine-readable output. `--alternative` may be repeated; `--status unresolved` records a preferred candidate that cannot currently satisfy the capability. Provider IDs and optional metadata are data only; never put API keys or tokens in these files.

## Provider classes

The director should describe choices generically and discover them at runtime:

- built-in skill (for example, an image-generation skill already provided by the client)
- MCP capability
- installed CLI (for example, a media workflow CLI)
- local renderer or deterministic editor
- user-selected hosted service

For a built-in image-generation skill, read and follow that skill's own execution contract before dispatching. The supplied image-generation contract prefers the built-in tool, forbids an API fallback without an explicit user choice, and requires project-bound outputs to be copied from the default generated-assets directory into the workspace. For an installed media CLI or MCP such as gflow, read its installed skill/tool documentation and invoke only its documented capability; do not execute a provider identifier from JSON as a command and do not infer that image/video support includes standalone music.

An adapter guide may name an example provider to show the interface, but routing must continue to work when it is absent. Record the selected provider, alternatives considered, capability checks, billing/auth status, prompt or brief, source references, output manifest, and verification evidence in the run record. Preserve source references and prompt lineage across image, video, and music derivatives.

## Source and capability discovery in the design workflow

Resolve art direction before production. Consider supplied assets, licensed stock, actual recordings, generated media, and local renderers independently. Search for good assets and check their terms; reference use is not publication permission. Discover host tools, connected capabilities, documented provider configuration, and configured services such as Gemini or fal.ai without assuming they exist or are authorized. Inspect credential presence only through approved configuration interfaces; never print or save key values, scan unrelated private files, or infer spend authority from a key. Built-in image support does not imply video or standalone music support.

A request for media authorizes the task within existing constraints, not an unbounded metered provider switch. Preserve preferred provider/interface selection and ask only unresolved consequential cost/privacy questions. Save prompt/input/output lineage, source/rights, and independent availability/capability/auth/cost evidence. Capability failures yield authorized alternatives or honest art-directed placeholders with replacement briefs. Keep concept approval separate from production release and never publish reference-only assets.
