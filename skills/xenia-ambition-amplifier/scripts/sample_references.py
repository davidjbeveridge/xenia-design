#!/usr/bin/env python3
"""Sample a diverse, replayable set of design references without network access."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "assets" / "reference-corpus.json"
MAX_COUNT = 50
DIMENSIONS = ("studio_group", "era", "category")
SAMPLER_SCHEMA = "1.1"


def load_corpus(path: Path = CORPUS) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    cards = data.get("cards") if isinstance(data, dict) else data
    if not isinstance(cards, list) or not cards:
        raise ValueError("corpus must contain a non-empty cards list")
    seen = set()
    for card in cards:
        if not isinstance(card, dict) or not isinstance(card.get("id"), str):
            raise ValueError("each reference card needs a string id")
        if card["id"] in seen:
            raise ValueError(f"duplicate reference id: {card['id']}")
        seen.add(card["id"])
        for key in ("title", "source", "mechanisms", "transfer_principle", "caution"):
            if not card.get(key):
                raise ValueError(f"reference {card['id']} missing {key}")
        if not isinstance(card["title"], str) or not isinstance(card["source"], str):
            raise ValueError(f"reference {card['id']} title/source must be strings")
        if not isinstance(card["mechanisms"], list) or not card["mechanisms"] or not all(isinstance(item, str) and item for item in card["mechanisms"]):
            raise ValueError(f"reference {card['id']} mechanisms must be a non-empty string list")
        for dimension in DIMENSIONS:
            if not isinstance(card.get(dimension, "unknown"), str):
                raise ValueError(f"reference {card['id']} {dimension} must be a string")
    return cards


def sample(cards: list[dict], seed: str, count: int) -> dict:
    if not isinstance(count, int) or count < 1 or count > min(MAX_COUNT, len(cards)):
        raise ValueError(f"count must be between 1 and {min(MAX_COUNT, len(cards))}")
    rng = random.Random(hashlib.sha256(str(seed).encode()).hexdigest())
    remaining = list(cards)
    # A seeded tie-break preserves replayability while the rarity score keeps
    # each successive pick from collapsing onto one era/category/studio.
    rng.shuffle(remaining)
    counts = {dimension: {} for dimension in DIMENSIONS}
    chosen = []
    for _ in range(count):
        def score(card):
            rarity = sum(1 / (1 + counts[d].get(card.get(d, "unknown"), 0)) for d in DIMENSIONS)
            return (rarity, rng.random())

        card = max(remaining, key=score)
        remaining.remove(card)
        chosen.append(card)
        for dimension in DIMENSIONS:
            value = card.get(dimension, "unknown")
            counts[dimension][value] = counts[dimension].get(value, 0) + 1
    return {
        "sampler_schema": SAMPLER_SCHEMA,
        "seed": str(seed),
        "count": count,
        "provenance": {
            "corpus": "xenia-ambition-amplifier/assets/reference-corpus.json",
            "imported_from": "supplied ChatGPT design discussion",
            "independently_verified": False,
            "audio_auditioned": False,
            "network_access": False,
            "cards_sha256": hashlib.sha256(json.dumps(cards, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        },
        "unprimed_branch": {
            "required": True,
            "instruction": "Run one parallel concept branch without these references, then compare mechanisms rather than copying surface style.",
        },
        "references": chosen,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True)
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        result = sample(load_corpus(), args.seed, args.count)
        encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive creation also rejects dangling symlinks and closes the
            # check-then-write race that a separate exists() check would leave.
            with args.out.open("x", encoding="utf-8") as handle:
                handle.write(encoded)
        else:
            sys.stdout.write(encoded)
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"sample_references: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
