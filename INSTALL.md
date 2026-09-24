# Installation

## Validate first

```bash
python3 validate_suite.py
python3 -m unittest discover -s tests -v
```

## Install for Codex

Personal, available in every repository:

```bash
python3 install.py --target codex-user
```

Repository-scoped:

```bash
python3 install.py --target codex-repo --repo /path/to/repository
```

Codex loads personal skills from `~/.codex/skills` and repository skills from `.agents/skills`.

## Install for Claude Code

Personal:

```bash
python3 install.py --target claude-user
```

Repository-scoped:

```bash
python3 install.py --target claude-repo --repo /path/to/repository
```

Claude Code loads personal skills from `~/.claude/skills` and repository skills from `.claude/skills`.

## Install for both personal locations

```bash
python3 install.py --target both-user
```

By default the installer copies directories and refuses to overwrite an existing skill. Use `--link` to create symlinks or `--force` to replace an existing destination. Use `--skills name-a,name-b` to install only selected skills.

## Upgrading an existing installation

Xenia uses `xenia-*` specialist names and the `$xenia` entry point. The multimodal specialist is now `xenia-multimodal-system`; existing `VISUAL_DESIGN_SYSTEM.md`, `DESIGN_PROJECT.md` and `.visual-design/` project contracts remain supported. Back up customized installed skill directories before replacing them with `--force`. Installation updates skills only; it does not rewrite any project's identity package, templates, preferences or agent instructions. Leave the original repository intact until a separate retirement/release decision.

For project adoption, invoke `xenia-project-setup` to inspect first and preview missing setup. Do not rerun the full multimodal bootstrap over an existing identity to migrate it; its `--update` option adds missing starter files only and is not a semantic upgrade of custom playbooks.

After verifying the new installation, move the old suite-specific skill directories to a backup outside your client's skill-discovery folder so they do not appear twice. Do not remove unrelated skills such as built-in `imagegen` or `gflow-cli`. The installer does not automatically delete legacy names or rewrite project instructions. `$xenia` resolves to the director; specialist-only installs include their declared dependencies.

## Optional tool dependencies

Most skills are instruction-only or use Python's standard library. Optional capabilities use:

- Node.js plus Playwright for `xenia-web-proof`.
- `ffprobe` / `ffmpeg` for deterministic video inspection and contact sheets.
- A browser or native screenshot tool for visual critique.
- A built-in skill, MCP server, installed CLI, local renderer, or user-selected hosted service for image, video, or music generation when the corresponding enrichment skill concludes that media is justified.
- `xenia-media-router` stores new user preferences at `$XDG_CONFIG_HOME/xenia-design/providers.json` (or `~/.config/xenia-design/providers.json`) and project overrides at `.visual-design/providers.json`. It falls back to the old `visual-design-skills/providers.json` user file when the new file is absent. The legacy file is not rewritten; the first new preference update preserves its other selections.
- A fresh-context subagent for the strongest `xenia-critic-loop`; the skill has a bounded single-context fallback.
- No extra services are required for `xenia-ambition-amplifier`; its entropy, replay, mutation, and lineage helper uses Python's standard library.
- `xenia-experience-lab` also uses only Python's standard library for parameter sampling, immutable archives and comparison metadata. Use an available renderer or generation capability for the actual artwork; the lab does not generate it.

Install the browser helper dependencies only when needed:

```bash
cd skills/xenia-web-proof/scripts
npm install
npx playwright install chromium
```

Set preferences without editing JSON:

```bash
python3 skills/xenia-media-router/scripts/provider_tool.py set image codex.imagegen
python3 skills/xenia-media-router/scripts/provider_tool.py set video gflow-cli
python3 skills/xenia-media-router/scripts/provider_tool.py set music music-provider --status unresolved --alternative local.synth
python3 skills/xenia-media-router/scripts/provider_tool.py resolve --project /path/to/project
```

## Experimental runtime

The director copy includes `runtime/`, its assets and `scripts/xenia.py`. Selective installation expands dependencies unless `--no-dependencies` is explicitly supplied. See [runtime usage](skills/xenia-design-director/references/runtime.md) for a zero-model example and receipt semantics. The runtime is not yet quality-qualified for release.

Optional authoring dependencies are Python `python-docx` and Pillow, a DOCX/PDF renderer, Node `@oai/artifact-tool`, and FFmpeg/FFprobe. Reuse existing installed capabilities. Installation copies skills; it does not install these tools, download models, authorize providers or alter project contracts. Run the installed CLI's `--json doctor` from outside the source checkout to inspect that host's capabilities.

For an isolated integration check:

```sh
python3 install.py --target codex-repo --repo /path/to/temporary-project --skills xenia-design-director
python3 /path/to/temporary-project/.agents/skills/xenia-design-director/scripts/xenia.py --json doctor
python3 scripts/verify_runtime.py --node /path/to/node --node-modules-root /path/to/node_modules --output /new/evidence/directory --browser
```

Before `--force`, copy the exact selected skill directories to a backup outside skill discovery and record their hashes. Manual uninstall means moving only those selected directories out of discovery. Manual rollback means restoring those exact backup copies and checking their hashes, while leaving unrelated skills and project `.visual-design/` data intact. The installer has no automatic uninstall or rollback command. Temporary external-project tests cover copy, selective dependency closure, upgrade isolation and this manual backup/restore procedure; they do not prove a live client reload or cross-platform release.

## Updating to 3.1

Use the existing installer/update procedure from the checked-out 3.1 branch or eventual release. The manifest includes five additional specialists in the `$xenia` closure. Preserve client project contracts, approved brand systems, provider preferences, and writing guidance. New workflow records are additive; historical runbooks do not require migration to remain readable. See [release notes](docs/RELEASE-3.1.0.md) for mode and verification changes.
