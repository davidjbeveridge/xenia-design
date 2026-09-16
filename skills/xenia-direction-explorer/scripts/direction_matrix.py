#!/usr/bin/env python3
"""Generate reproducible visual-direction skeletons from independent axes."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import sys
from pathlib import Path
from typing import Any

AXES_PATH = Path(__file__).resolve().parent.parent / "assets" / "direction-axes.json"


def seeded_rng(seed: str | None) -> tuple[random.Random, str]:
    used = seed or secrets.token_hex(16)
    digest = hashlib.sha256(used.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest, "big")), used


def parse_assignment(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("expected axis=value")
    axis, item = value.split("=", 1)
    axis, item = axis.strip(), item.strip()
    if not axis or not item:
        raise argparse.ArgumentTypeError("expected non-empty axis=value")
    return axis, item


def load_axes() -> dict[str, list[str]]:
    data = json.loads(AXES_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("direction axes must be a JSON object")
    for name, values in data.items():
        if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
            raise ValueError(f"axis {name!r} must be a non-empty string list")
    return data


def choose(rng: random.Random, axis: str, values: list[str], locked: dict[str, str], excluded: dict[str, set[str]]) -> str:
    if axis in locked:
        return locked[axis]
    candidates = [value for value in values if value not in excluded.get(axis, set())]
    if not candidates:
        raise ValueError(f"all values excluded for axis {axis!r}")
    return rng.choice(candidates)


def generate(count: int, seed: str | None, locks: list[tuple[str, str]], excludes: list[tuple[str, str]]) -> dict[str, Any]:
    if count < 1 or count > 100:
        raise ValueError("count must be between 1 and 100")
    axes = load_axes()
    locked = dict(locks)
    excluded: dict[str, set[str]] = {}
    for axis, value in excludes:
        excluded.setdefault(axis, set()).add(value)

    for axis, value in locks:
        if axis not in axes:
            raise ValueError(f"unknown locked axis {axis!r}")
        if value not in axes[axis]:
            raise ValueError(f"locked value {value!r} is not in axis {axis!r}")
    for axis, value in excludes:
        if axis not in axes:
            raise ValueError(f"unknown excluded axis {axis!r}")
        if value not in axes[axis]:
            raise ValueError(f"excluded value {value!r} is not in axis {axis!r}")

    rng, used_seed = seeded_rng(seed)
    axis_order = list(axes)
    directions: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    attempts = 0
    max_attempts = count * 100

    while len(directions) < count and attempts < max_attempts:
        attempts += 1
        values = {axis: choose(rng, axis, axes[axis], locked, excluded) for axis in axis_order}
        signature = tuple(values[axis] for axis in axis_order)
        if signature in seen:
            continue
        seen.add(signature)
        directions.append({"id": f"direction-{len(directions) + 1:02d}", **values})

    if len(directions) < count:
        raise ValueError(f"could only generate {len(directions)} unique directions under the supplied constraints")

    return {
        "seed": used_seed,
        "count": count,
        "axis_order": axis_order,
        "locks": locked,
        "excludes": {key: sorted(values) for key, values in excluded.items()},
        "directions": directions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--seed")
    parser.add_argument("--lock", action="append", default=[], type=parse_assignment, metavar="AXIS=VALUE")
    parser.add_argument("--exclude", action="append", default=[], type=parse_assignment, metavar="AXIS=VALUE")
    parser.add_argument("--format", choices=["json", "text"], default="json")
    args = parser.parse_args()
    try:
        payload = generate(args.count, args.seed, args.lock, args.exclude)
    except ValueError as exc:
        print(f"direction_matrix: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"seed={payload['seed']}", file=sys.stderr)
        for item in payload["directions"]:
            print(item["id"])
            for axis in payload["axis_order"]:
                print(f"  {axis}: {item[axis]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
