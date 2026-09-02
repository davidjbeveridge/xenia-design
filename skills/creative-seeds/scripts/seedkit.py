#!/usr/bin/env python3
"""Generate reproducible external entropy with no third-party dependencies."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import string
import sys
from pathlib import Path
from typing import Any, Iterable

BANK_PATH = Path(__file__).resolve().parent.parent / "assets" / "word-banks.json"


def _rng(seed: str | None) -> tuple[random.Random, str]:
    used_seed = seed if seed is not None else secrets.token_hex(16)
    digest = hashlib.sha256(used_seed.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest, "big")), used_seed


def _banks() -> dict[str, list[str]]:
    data = json.loads(BANK_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(v, list) for v in data.values()):
        raise ValueError(f"Invalid word bank file: {BANK_PATH}")
    return data


def _emit(kind: str, values: Any, seed: str, fmt: str) -> None:
    payload = {"kind": kind, "seed": seed, "values": values}
    if fmt == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    if isinstance(values, list):
        for value in values:
            if isinstance(value, list):
                print("\t".join(map(str, value)))
            else:
                print(value)
    else:
        print(values)
    print(f"seed={seed}", file=sys.stderr)


def _sample_words(rng: random.Random, pool: list[str], count: int, unique: bool) -> list[str]:
    if count < 0:
        raise ValueError("count must be non-negative")
    if unique:
        if count > len(pool):
            raise ValueError(f"requested {count} unique values from a pool of {len(pool)}")
        return rng.sample(pool, count)
    return [rng.choice(pool) for _ in range(count)]


def _pool_for(bank_name: str, banks: dict[str, list[str]]) -> list[str]:
    if bank_name == "all":
        return sorted({word for values in banks.values() for word in values})
    if bank_name not in banks:
        raise ValueError(f"unknown bank {bank_name!r}; choose from: all, {', '.join(sorted(banks))}")
    return banks[bank_name]


def _alphabet(name: str) -> str:
    options = {
        "alnum": string.ascii_letters + string.digits,
        "lower-alnum": string.ascii_lowercase + string.digits,
        "hex": string.hexdigits.lower()[:16],
        "base64url": string.ascii_letters + string.digits + "-_",
    }
    return options[name]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="seedkit 1.0.0")
    sub = parser.add_subparsers(dest="command", required=True)

    p_string = sub.add_parser("string", help="generate a random or reproducible string")
    p_string.add_argument("--length", type=int, default=64)
    p_string.add_argument("--alphabet", choices=["alnum", "lower-alnum", "hex", "base64url"], default="alnum")
    p_string.add_argument("--seed")
    p_string.add_argument("--format", choices=["text", "json"], default="text")

    p_words = sub.add_parser("words", help="sample words from bundled generic banks")
    p_words.add_argument("--count", type=int, default=10)
    p_words.add_argument("--bank", default="all")
    p_words.add_argument("--unique", action="store_true")
    p_words.add_argument("--seed")
    p_words.add_argument("--format", choices=["text", "json"], default="text")

    p_pairs = sub.add_parser("pairs", help="sample two-column word pairings")
    p_pairs.add_argument("--count", type=int, default=10)
    p_pairs.add_argument("--left-bank", default="adjectives")
    p_pairs.add_argument("--right-bank", default="objects")
    p_pairs.add_argument("--seed")
    p_pairs.add_argument("--format", choices=["text", "json"], default="text")

    p_matrix = sub.add_parser("matrix", help="sample one value from each requested bank per row")
    p_matrix.add_argument("--count", type=int, default=10)
    p_matrix.add_argument("--banks", default="moods,systems,places")
    p_matrix.add_argument("--seed")
    p_matrix.add_argument("--format", choices=["text", "json"], default="text")

    p_numbers = sub.add_parser("numbers", help="sample integers from an inclusive range")
    p_numbers.add_argument("--count", type=int, default=10)
    p_numbers.add_argument("--min", dest="minimum", type=int, default=0)
    p_numbers.add_argument("--max", dest="maximum", type=int, default=100)
    p_numbers.add_argument("--unique", action="store_true")
    p_numbers.add_argument("--seed")
    p_numbers.add_argument("--format", choices=["text", "json"], default="text")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rng, used_seed = _rng(args.seed)
    banks = _banks()

    try:
        if args.command == "string":
            if args.length < 0:
                raise ValueError("length must be non-negative")
            value = "".join(rng.choice(_alphabet(args.alphabet)) for _ in range(args.length))
            _emit("string", value, used_seed, args.format)
        elif args.command == "words":
            values = _sample_words(rng, _pool_for(args.bank, banks), args.count, args.unique)
            _emit("words", values, used_seed, args.format)
        elif args.command == "pairs":
            left = _pool_for(args.left_bank, banks)
            right = _pool_for(args.right_bank, banks)
            values = [[rng.choice(left), rng.choice(right)] for _ in range(args.count)]
            _emit("pairs", values, used_seed, args.format)
        elif args.command == "matrix":
            names = [part.strip() for part in args.banks.split(",") if part.strip()]
            if not names:
                raise ValueError("--banks must contain at least one bank")
            pools = [_pool_for(name, banks) for name in names]
            rows = [[rng.choice(pool) for pool in pools] for _ in range(args.count)]
            values = {"columns": names, "rows": rows}
            _emit("matrix", values, used_seed, args.format)
        elif args.command == "numbers":
            if args.minimum > args.maximum:
                raise ValueError("--min cannot exceed --max")
            population = range(args.minimum, args.maximum + 1)
            if args.unique:
                if args.count > len(population):
                    raise ValueError("unique count exceeds the numeric range")
                values = rng.sample(list(population), args.count)
            else:
                values = [rng.randint(args.minimum, args.maximum) for _ in range(args.count)]
            _emit("numbers", values, used_seed, args.format)
        return 0
    except ValueError as exc:
        print(f"seedkit: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
