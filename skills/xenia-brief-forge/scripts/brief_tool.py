#!/usr/bin/env python3
"""Validate and render a visual-design brief using Python's standard library."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_PATHS = [
    "artifact.name",
    "artifact.surface",
    "artifact.platform",
    "artifact.scope",
    "product_truth.audience",
    "product_truth.primary_job",
    "creative_direction.mode",
    "creative_direction.core_idea",
    "creative_direction.composition",
    "creative_direction.typography",
    "creative_direction.color_strategy",
    "motion.reduced_motion",
]

LIST_PATHS = [
    "artifact.required_states",
    "product_truth.required_content",
    "product_truth.prohibited_inventions",
    "product_truth.functional_requirements",
    "creative_direction.emotional_target",
    "signature_moves",
    "anti_patterns",
    "responsive_and_accessibility.viewports",
    "acceptance.rendered_states",
    "acceptance.deterministic_checks",
]

ALLOWED_MODES = {"greenfield", "broad-redesign", "system-extension", "polish"}
AMBITION_LEVELS = {"standard", "showcase", "frontier"}
VAGUE_WORDS = {"beautiful", "bold", "clean", "cool", "modern", "premium", "sleek", "stunning", "unique"}


def get_path(data: dict[str, Any], dotted: str) -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def validate(data: dict[str, Any]) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    for path in REQUIRED_PATHS:
        value = get_path(data, path)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"missing required value: {path}")

    for path in LIST_PATHS:
        value = get_path(data, path)
        if not isinstance(value, list):
            errors.append(f"expected list: {path}")

    mode = get_path(data, "creative_direction.mode")
    if mode not in ALLOWED_MODES:
        errors.append(f"creative_direction.mode must be one of {sorted(ALLOWED_MODES)}")

    moves = get_path(data, "signature_moves")
    if isinstance(moves, list):
        if len(moves) > 3:
            errors.append("signature_moves must contain at most 3 entries")
        if not moves:
            warnings.append("no signature move is defined; the direction may remain generic")

    experience = get_path(data, "signature_experience")
    if not isinstance(experience, dict):
        errors.append("signature_experience must be an object")
    else:
        level = experience.get("ambition_level")
        if level not in AMBITION_LEVELS:
            errors.append(f"signature_experience.ambition_level must be one of {sorted(AMBITION_LEVELS)}")
        if level in {"showcase", "frontier"}:
            for field in ("experience_promise", "defining_moment", "design_integration", "first_proof"):
                if not str(experience.get(field, "")).strip():
                    errors.append(f"{field} is required for a {level} signature_experience")
            for field in ("must_survive_simplification", "may_simplify"):
                if not isinstance(experience.get(field), list):
                    errors.append(f"signature_experience.{field} must be a list")
            if not experience.get("must_survive_simplification"):
                errors.append("signature_experience.must_survive_simplification must name the idea that cannot be silently downgraded")

    anti = get_path(data, "anti_patterns")
    if isinstance(anti, list) and len(anti) < 3:
        warnings.append("define at least 3 concrete anti-patterns")

    if mode == "system-extension":
        components = get_path(data, "existing_system.reusable_components")
        tokens = get_path(data, "existing_system.token_sources")
        if not isinstance(components, list) or not components:
            errors.append("system-extension requires existing_system.reusable_components")
        if not isinstance(tokens, list) or not tokens:
            warnings.append("system-extension has no existing_system.token_sources")

    threshold = get_path(data, "acceptance.critic_threshold")
    if not isinstance(threshold, (int, float)) or not 0 <= float(threshold) <= 10:
        errors.append("acceptance.critic_threshold must be a number from 0 to 10")

    direction_text = json.dumps(get_path(data, "creative_direction") or {}).lower()
    vague_hits = sorted(word for word in VAGUE_WORDS if word in direction_text)
    if vague_hits:
        warnings.append("translate vague aesthetic words into observable decisions: " + ", ".join(vague_hits))

    prohibited = get_path(data, "product_truth.prohibited_inventions")
    if isinstance(prohibited, list) and not prohibited:
        warnings.append("product_truth.prohibited_inventions is empty")

    viewports = get_path(data, "responsive_and_accessibility.viewports")
    if isinstance(viewports, list) and not viewports:
        warnings.append("no target viewports are defined")

    return {"errors": errors, "warnings": warnings}


def render_markdown(data: dict[str, Any]) -> str:
    lines: list[str] = [f"# Design brief: {get_path(data, 'artifact.name') or 'Untitled'}", ""]

    def section(title: str, value: Any) -> None:
        lines.append(f"## {title}")
        if isinstance(value, dict):
            for key, item in value.items():
                label = key.replace("_", " ").title()
                if isinstance(item, list):
                    lines.append(f"### {label}")
                    if item:
                        lines.extend(f"- {entry}" for entry in item)
                    else:
                        lines.append("- None recorded")
                else:
                    lines.append(f"- **{label}:** {item}")
        elif isinstance(value, list):
            lines.extend(f"- {entry}" for entry in value) if value else lines.append("- None recorded")
        else:
            lines.append(str(value))
        lines.append("")

    for key in [
        "artifact", "product_truth", "creative_direction", "signature_moves", "signature_experience", "experience_composition", "anti_patterns",
        "existing_system", "imagery", "motion", "copy", "responsive_and_accessibility",
        "implementation", "acceptance"
    ]:
        section(key.replace("_", " ").title(), data.get(key))
    return "\n".join(lines).rstrip() + "\n"


def load(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("brief root must be a JSON object")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_validate = sub.add_parser("validate")
    p_validate.add_argument("brief", type=Path)
    p_validate.add_argument("--format", choices=["json", "text"], default="text")
    p_validate.add_argument("--out", type=Path)
    p_render = sub.add_parser("render")
    p_render.add_argument("brief", type=Path)
    p_render.add_argument("--out", type=Path)
    args = parser.parse_args()

    try:
        data = load(args.brief)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"brief_tool: {exc}", file=sys.stderr)
        return 2

    result = validate(data)
    if args.command == "validate":
        if args.format == "json":
            output = json.dumps(result, indent=2, sort_keys=True) + "\n"
        else:
            lines = [f"ERROR: {issue}" for issue in result["errors"]]
            lines.extend(f"WARNING: {issue}" for issue in result["warnings"])
            if not lines:
                lines.append("OK: brief is valid")
            output = "\n".join(lines) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
        return 1 if result["errors"] else 0

    text = render_markdown(data)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
