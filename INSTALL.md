# Installation

## Validate first

```bash
python validate_suite.py
python -m unittest discover -s tests -v
```

## Install for Codex

Personal, available in every repository:

```bash
python install.py --target codex-user
```

Repository-scoped:

```bash
python install.py --target codex-repo --repo /path/to/repository
```

Codex loads personal skills from `~/.agents/skills` and repository skills from `.agents/skills`.

## Install for Claude Code

Personal:

```bash
python install.py --target claude-user
```

Repository-scoped:

```bash
python install.py --target claude-repo --repo /path/to/repository
```

Claude Code loads personal skills from `~/.claude/skills` and repository skills from `.claude/skills`.

## Install for both personal locations

```bash
python install.py --target both-user
```

By default the installer copies directories and refuses to overwrite an existing skill. Use `--link` to create symlinks or `--force` to replace an existing destination. Use `--skills name-a,name-b` to install only selected skills.

## Optional tool dependencies

Most skills are instruction-only or use Python's standard library. Optional capabilities use:

- Node.js plus Playwright for `web-visual-proof`.
- `ffprobe` / `ffmpeg` for deterministic video inspection and contact sheets.
- A browser or native screenshot tool for visual critique.
- An image-generation tool for `image-design-enrichment`.
- A video-generation tool only when `motion-design-enrichment` concludes that generated motion is justified.
- A fresh-context subagent for the strongest `visual-critic-loop`; the skill has a bounded single-context fallback.

Install the browser helper dependencies only when needed:

```bash
cd skills/web-visual-proof/scripts
npm install
npx playwright install chromium
```
