#!/usr/bin/env python3
"""Build a stable, implementation-blind prompt packet for a visual critic."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_RUBRIC = Path(__file__).resolve().parent.parent / "assets" / "critic-rubric.json"


def read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def build_packet(brief: dict[str, Any], rubric: dict[str, Any], screenshots: list[Path], references: list[Path], iteration: int) -> str:
    dimensions = rubric.get("dimensions", [])
    rubric_lines = [f"- `{d['id']}` ({d['weight']}%): {d['label']}" for d in dimensions]
    screenshot_lines = [f"- `{path}`" for path in screenshots]
    reference_lines = [f"- `{path}`" for path in references] or ["- None"]

    return f"""# Visual critic packet — iteration {iteration}

You are an independent visual-design critic. Review only the attached renders, the design contract below, and optional references. You do not know how the work was implemented, how long it took, or why prior decisions were made. Do not ask for source code.

## Current renders
{chr(10).join(screenshot_lines)}

## Quality references
Treat these as a quality baseline or moodboard, not a layout or identity to copy.
{chr(10).join(reference_lines)}

## Design contract
```json
{json.dumps(brief, indent=2, sort_keys=True)}
```

## Scoring rubric
{chr(10).join(rubric_lines)}

## Instructions

1. Evaluate the intended aesthetic and product purpose.
2. Imagine how an excellent design studio would execute that same intent.
3. Review overall composition and hierarchy before fine details.
4. Penalize visible generic AI defaults, excessive effects, filler, weak copy, and repeated patterns when they are unearned.
5. Give tight, visible, location-specific evidence.
6. Return at most {rubric.get('max_top_gaps', 3)} repair gaps.
7. Do not redesign the product into a different concept.
8. Return JSON only, matching the schema in the visual-critic-loop protocol. Set `iteration` to {iteration}.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", required=True, type=Path)
    parser.add_argument("--rubric", type=Path, default=DEFAULT_RUBRIC)
    parser.add_argument("--screenshot", action="append", required=True, type=Path)
    parser.add_argument("--reference", action="append", default=[], type=Path)
    parser.add_argument("--iteration", type=int, default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    try:
        brief = read_json(args.brief)
        rubric = read_json(args.rubric)
        if args.iteration < 1:
            raise ValueError("iteration must be at least 1")
        packet = build_packet(brief, rubric, args.screenshot, args.reference, args.iteration)
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print(f"build_critic_packet: {exc}", file=sys.stderr)
        return 2

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(packet, encoding="utf-8")
    else:
        print(packet, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
