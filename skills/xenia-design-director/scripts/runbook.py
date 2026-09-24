#!/usr/bin/env python3
"""Initialize and validate the xenia-design-director run record."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


def workflow_module():
    path = Path(__file__).resolve().parents[2] / "xenia-discovery" / "scripts" / "discovery_tool.py"
    spec = importlib.util.spec_from_file_location("xenia_workflow", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "run-record.template.json"
SCOPES = {"greenfield", "broad-redesign", "system-extension", "polish", "focused-fix", "critique-only"}
AMBITIONS = {"standard", "showcase", "frontier"}
EXPERIENCE_FREEDOMS = {"constrained", "broad"}
IDENTITY_FIDELITIES = {"strict", "evolve", "open"}
FINAL_STATUSES = {"applied", "skipped", "not-applicable"}
EXPECTED_TECHNIQUES = {
    "external-entropy": "xenia-creative-seeds",
    "ambitious-directions": "xenia-direction-explorer",
    "ambition-amplification": "xenia-ambition-amplifier",
    "fresh-context-critic": "xenia-critic-loop",
    "image-enrichment": "xenia-image-enrichment",
    "motion-enrichment": "xenia-motion-enrichment",
    "subtraction": "xenia-subtraction",
    "ai-tell-removal": "xenia-ai-tell-audit",
    "copy-rewrite": "xenia-copy-polish",
}
ROUTES = {
    "greenfield": ["xenia-creative-seeds", "xenia-direction-explorer", "xenia-ambition-amplifier", "xenia-brief-forge", "signature-prototype", "implementation", "rendered-proof", "xenia-critic-loop", "xenia-image-enrichment", "xenia-motion-enrichment", "xenia-subtraction", "xenia-ai-tell-audit", "xenia-copy-polish", "xenia-production-gate"],
    "broad-redesign": ["xenia-creative-seeds", "xenia-direction-explorer", "xenia-ambition-amplifier", "xenia-brief-forge", "signature-prototype", "implementation", "rendered-proof", "xenia-critic-loop", "xenia-image-enrichment", "xenia-motion-enrichment", "xenia-subtraction", "xenia-ai-tell-audit", "xenia-copy-polish", "xenia-production-gate"],
    "system-extension": ["existing-system-extraction", "xenia-brief-forge", "implementation", "rendered-proof", "xenia-critic-loop", "xenia-subtraction", "xenia-ai-tell-audit", "xenia-copy-polish", "xenia-production-gate"],
    "polish": ["rendered-proof", "xenia-critic-loop", "xenia-subtraction", "xenia-ai-tell-audit", "xenia-copy-polish", "xenia-production-gate"],
    "focused-fix": ["focused-edit", "focused-render", "xenia-production-gate"],
    "critique-only": ["rendered-proof", "xenia-critic-loop"],
}

EXPERIENCE_SCOPES = {"greenfield", "broad-redesign", "system-extension", "polish"}


def route_for(scope: str, ambition: str, experience_freedom: str) -> list[str]:
    """Return the scope route, optionally opening the experience-design path."""
    route = list(ROUTES[scope])
    if scope not in EXPERIENCE_SCOPES or ambition not in {"showcase", "frontier"} or experience_freedom != "broad":
        return route

    creative = ["xenia-creative-seeds", "xenia-direction-explorer", "xenia-ambition-amplifier"]
    additions = [
        "xenia-media-router",
        "xenia-experience-lab",
        "experience-composition",
    ]
    if scope == "polish":
        # Broad polish becomes a complete experiential creation route before
        # returning to the established proof and repair stages.
        return [*creative, *additions, "xenia-brief-forge", "signature-prototype", "implementation", *route]

    brief_index = route.index("xenia-brief-forge")
    if scope == "system-extension":
        # Keep extraction first, then explicitly reopen the creative ledger and
        # retain the complete prototype/implementation sequence.
        route = route[:brief_index] + [*creative, *additions] + route[brief_index:]
        implementation_index = route.index("implementation")
        route.insert(implementation_index, "signature-prototype")
    else:
        route[brief_index:brief_index] = additions
    return route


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


def initialize(
    scope: str,
    task_id: str,
    summary: str,
    ambition: str = "standard",
    experience_freedom: str = "constrained",
    identity_fidelity: str = "strict",
    mode: str = "autopilot",
    media: list[str] | None = None,
    delivery_stage: str = "production",
) -> dict[str, Any]:
    record = read_object(TEMPLATE)
    record["task"] = {
        "id": task_id,
        "summary": summary,
        "scope": scope,
        "ambition": ambition,
        "experience_freedom": experience_freedom,
        "identity_fidelity": identity_fidelity,
    }
    record["route"] = route_for(scope, ambition, experience_freedom)
    broad_experience = scope in EXPERIENCE_SCOPES and ambition in {"showcase", "frontier"} and experience_freedom == "broad"
    if scope in {"system-extension", "polish"} and not broad_experience:
        if scope == "system-extension":
            reasons = {
                "external-entropy": "Existing-system fidelity suppresses external divergence unless explicitly reopened.",
                "ambitious-directions": "Existing-system fidelity suppresses broad art-direction exploration unless explicitly reopened.",
                "ambition-amplification": "Existing-system fidelity suppresses a new showcase concept unless explicitly reopened.",
            }
        else:
            reasons = {
                "external-entropy": "Polish route preserves the established direction rather than reopening divergence.",
                "ambitious-directions": "Polish route improves the established direction rather than replacing it.",
                "ambition-amplification": "Polish route improves the established direction rather than inventing a new showcase concept.",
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
    record["workflow"] = workflow_module().initial(mode, media, delivery_stage, scope)
    if scope not in {"focused-fix", "critique-only"}:
        prefix = ["xenia-discovery"]
        creative = scope in {"greenfield", "broad-redesign"} or broad_experience
        if creative:
            prefix += ["xenia-design-research", "naming-if-needed"]
        offset = 1 if record["route"][0] == "existing-system-extraction" else 0
        record["route"][offset:offset] = prefix
        if creative:
            meaning_index = record["route"].index("xenia-ambition-amplifier") + 1
            record["route"].insert(meaning_index, "xenia-visual-metaphor")
            index = record["route"].index("xenia-brief-forge")
            record["route"][index:index] = ["concept-visualization", "studio-review-or-delegated-selection"]
            # Media is concept-bearing before a full build, not only a late embellishment.
            for name in ("xenia-image-enrichment", "xenia-motion-enrichment"):
                if name in record["route"]:
                    record["route"].remove(name)
            index = record["route"].index("concept-visualization")
            media_steps = [name for name in ("xenia-media-router", "xenia-image-enrichment", "xenia-iconography", "xenia-motion-enrichment") if name not in record["route"]]
            record["route"][index:index] = media_steps
        record["route"].append("user-feedback-and-iteration")
    return record


def validate(record: dict[str, Any], final: bool) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    task = record.get("task")
    if not isinstance(task, dict):
        errors.append("task must be an object")
        task = {}
    scope = task.get("scope")
    if not isinstance(scope, str) or scope not in SCOPES:
        errors.append(f"task.scope must be one of {sorted(SCOPES)}")
    for field, allowed in (
        ("ambition", AMBITIONS),
        ("experience_freedom", EXPERIENCE_FREEDOMS),
        ("identity_fidelity", IDENTITY_FIDELITIES),
    ):
        # These fields were added after the initial record format. Omit them
        # from older records without making those records invalid.
        if field in task and (not isinstance(task[field], str) or task[field] not in allowed):
            errors.append(f"task.{field} must be one of {sorted(allowed)}")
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
    if "workflow" in record:
        result = workflow_module().validate_workflow(record["workflow"], final)
        errors.extend(result["errors"])
        warnings.extend(result["warnings"])
    return {"errors": errors, "warnings": warnings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--scope", choices=sorted(SCOPES), required=True)
    init.add_argument("--task-id", default="")
    init.add_argument("--summary", default="")
    init.add_argument("--ambition", choices=sorted(AMBITIONS), default="standard")
    init.add_argument("--experience-freedom", choices=sorted(EXPERIENCE_FREEDOMS), default="constrained")
    init.add_argument("--identity-fidelity", choices=sorted(IDENTITY_FIDELITIES), default="strict")
    init.add_argument("--mode", choices=["studio", "autopilot"], default="autopilot")
    init.add_argument("--medium", action="append", choices=sorted(workflow_module().MEDIA))
    init.add_argument("--delivery-stage", choices=["concept", "prototype", "production"], default="production")
    init.add_argument("--out", type=Path)
    check = sub.add_parser("validate")
    check.add_argument("record", type=Path)
    check.add_argument("--final", action="store_true")
    check.add_argument("--format", choices=("json", "text"), default="text")
    args = parser.parse_args()

    try:
        if args.command == "init":
            write_json(initialize(args.scope, args.task_id, args.summary, args.ambition, args.experience_freedom, args.identity_fidelity, args.mode, args.medium, args.delivery_stage), args.out)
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
