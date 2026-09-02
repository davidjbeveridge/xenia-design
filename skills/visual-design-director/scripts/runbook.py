#!/usr/bin/env python3
"""Initialize and validate the visual-design-director run record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "run-record.template.json"
SCOPES = {"greenfield", "broad-redesign", "system-extension", "polish", "focused-fix", "critique-only"}
FINAL_STATUSES = {"applied", "skipped", "not-applicable"}
EXPECTED_TECHNIQUES = {
    "external-entropy": "creative-seeds",
    "ambitious-directions": "design-direction-explorer",
    "fresh-context-critic": "visual-critic-loop",
    "image-enrichment": "image-design-enrichment",
    "motion-enrichment": "motion-design-enrichment",
    "subtraction": "design-subtraction",
    "ai-tell-removal": "ai-tell-audit",
    "copy-rewrite": "visual-copy-polish",
}
ROUTES = {
    "greenfield": ["creative-seeds", "design-direction-explorer", "design-brief-forge", "implementation", "rendered-proof", "visual-critic-loop", "image-design-enrichment", "motion-design-enrichment", "design-subtraction", "ai-tell-audit", "visual-copy-polish", "production-design-gate"],
    "broad-redesign": ["creative-seeds", "design-direction-explorer", "design-brief-forge", "implementation", "rendered-proof", "visual-critic-loop", "image-design-enrichment", "motion-design-enrichment", "design-subtraction", "ai-tell-audit", "visual-copy-polish", "production-design-gate"],
    "system-extension": ["existing-system-extraction", "design-brief-forge", "implementation", "rendered-proof", "visual-critic-loop", "design-subtraction", "ai-tell-audit", "visual-copy-polish", "production-design-gate"],
    "polish": ["rendered-proof", "visual-critic-loop", "design-subtraction", "ai-tell-audit", "visual-copy-polish", "production-design-gate"],
    "focused-fix": ["focused-edit", "focused-render", "production-design-gate"],
    "critique-only": ["rendered-proof", "visual-critic-loop"],
}


def read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("root must be a JSON object")
    return value


def write_json(value: Any, path: Path | None) -> None:
    text = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def initialize(scope: str, task_id: str, summary: str) -> dict[str, Any]:
    record = read_object(TEMPLATE)
    record["task"] = {"id": task_id, "summary": summary, "scope": scope}
    record["route"] = ROUTES[scope]
    if scope in {"system-extension", "polish"}:
        if scope == "system-extension":
            reasons = {
                "external-entropy": "Existing-system fidelity suppresses external divergence unless explicitly reopened.",
                "ambitious-directions": "Existing-system fidelity suppresses broad art-direction exploration unless explicitly reopened.",
            }
        else:
            reasons = {
                "external-entropy": "Polish route preserves the established direction rather than reopening divergence.",
                "ambitious-directions": "Polish route improves the established direction rather than replacing it.",
            }
        for technique in record["techniques"]:
            if technique["id"] in reasons:
                technique.update({"status": "skipped", "rationale": reasons[technique["id"]]})
    elif scope == "focused-fix":
        for technique in record["techniques"]:
            technique.update({"status": "not-applicable", "rationale": "Focused fix; use only if the local issue expands into broader visual judgment."})
    elif scope == "critique-only":
        for technique in record["techniques"]:
            if technique["id"] == "fresh-context-critic":
                continue
            technique.update({"status": "not-applicable", "rationale": "Critique-only route does not alter the artifact."})
    return record


def validate(record: dict[str, Any], final: bool) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    task = record.get("task")
    if not isinstance(task, dict):
        errors.append("task must be an object")
        task = {}
    scope = task.get("scope")
    if scope not in SCOPES:
        errors.append(f"task.scope must be one of {sorted(SCOPES)}")
    if not str(task.get("summary", "")).strip():
        warnings.append("task.summary is empty")
    techniques = record.get("techniques")
    if not isinstance(techniques, list):
        errors.append("techniques must be an array")
        techniques = []
    by_id = {item.get("id"): item for item in techniques if isinstance(item, dict)}
    missing = sorted(set(EXPECTED_TECHNIQUES) - set(by_id))
    extra = sorted(set(by_id) - set(EXPECTED_TECHNIQUES))
    if missing:
        errors.append("missing techniques: " + ", ".join(missing))
    if extra:
        warnings.append("unknown techniques: " + ", ".join(extra))
    for technique_id, skill in EXPECTED_TECHNIQUES.items():
        item = by_id.get(technique_id)
        if not item:
            continue
        if item.get("skill") != skill:
            errors.append(f"{technique_id}.skill must be {skill}")
        status = item.get("status")
        allowed = FINAL_STATUSES if final else FINAL_STATUSES | {"pending"}
        if status not in allowed:
            errors.append(f"{technique_id}.status must be one of {sorted(allowed)}")
        if status in FINAL_STATUSES and not str(item.get("rationale", "")).strip():
            errors.append(f"{technique_id} needs a rationale")
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            errors.append(f"{technique_id}.evidence must be an array")
        elif status == "applied" and not evidence:
            warnings.append(f"{technique_id} is applied but has no evidence location")
    if final:
        gate = record.get("gate")
        if not isinstance(gate, dict) or gate.get("status") not in {"PASS", "CONDITIONAL", "FAIL", "not-applicable"}:
            errors.append("final record gate.status must be PASS, CONDITIONAL, FAIL, or not-applicable")
    return {"errors": errors, "warnings": warnings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--scope", choices=sorted(SCOPES), required=True)
    init.add_argument("--task-id", default="")
    init.add_argument("--summary", default="")
    init.add_argument("--out", type=Path)
    check = sub.add_parser("validate")
    check.add_argument("record", type=Path)
    check.add_argument("--final", action="store_true")
    check.add_argument("--format", choices=("json", "text"), default="text")
    args = parser.parse_args()

    try:
        if args.command == "init":
            write_json(initialize(args.scope, args.task_id, args.summary), args.out)
            return 0
        record = read_object(args.record)
        result = validate(record, args.final)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"runbook: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        for error in result["errors"]:
            print(f"ERROR: {error}")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
        if not result["errors"] and not result["warnings"]:
            print("OK: run record is valid")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
