---
name: xenia-creative-seeds
description: Generates real random or reproducible strings, words, numbers, pairings, and multi-column idea matrices with a local deterministic script. Use when a task needs entropy, unbiased variation, sampling, brainstorming seeds, synthetic labels, test data, or “random words.” Use this instead of asking a language model to pretend to be random. This is generic and not design-specific.
license: MIT
compatibility: Requires Python 3.9+ only; no network or third-party packages.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: generic-utility
---

# Xenia Creative Seeds

Use `scripts/seedkit.py`. Do not generate randomness in prose.

## Rules

1. For one-off unpredictability, omit `--seed`; the script creates and reports a cryptographic seed.
2. For reproducibility, pass `--seed <text>` and preserve the returned seed in the work log.
3. Prefer JSON output when another tool or agent consumes the result.
4. Do not interpret the seed inside this skill. Return external entropy; the calling workflow assigns meaning.
5. Do not expose an internal seed in a user-facing design unless the user asks for it.

## Examples

```bash
python scripts/seedkit.py string --length 96 --format json
python scripts/seedkit.py words --count 50 --bank all --unique --format json
python scripts/seedkit.py pairs --count 12 --left-bank materials --right-bank motions --seed launch-3 --format json
python scripts/seedkit.py matrix --count 8 --banks moods,systems,places --format json
python scripts/seedkit.py numbers --count 10 --min 0 --max 999 --seed experiment-a --format json
```

Read [references/examples.md](references/examples.md) for integration patterns.
