# Integration patterns

## Design exploration

Generate one reproducible seed string, then pass it to `design-direction-explorer`:

```bash
python ../creative-seeds/scripts/seedkit.py string --length 64 --format json > design-artifacts/seed.json
```

## Generic brainstorming

```bash
python scripts/seedkit.py words --count 50 --unique --format text
```

## Synthetic names or labels

```bash
python scripts/seedkit.py pairs --count 30 --left-bank adjectives --right-bank objects --seed fixtures-v1 --format json
```

## Test reproducibility

Use a stable seed checked into a fixture. Do not rely on the script's no-seed mode in automated tests.
