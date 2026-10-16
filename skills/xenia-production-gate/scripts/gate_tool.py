#!/usr/bin/env python3
"""Compile design evidence into a deterministic PASS / CONDITIONAL / FAIL report."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


PASS_STATUSES = {"pass", "passed", "ok", "success"}
SEVERE_GAPS = {"critical", "high"}


@dataclass
class Issue:
    code: str
    level: str
    message: str
    source: str
    evidence: dict[str, Any] = field(default_factory=dict)
    waived: bool = False
    waiver: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "level": self.level,
            "message": self.message,
            "source": self.source,
            "evidence": self.evidence,
            "waived": self.waived,
            "waiver": self.waiver,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow-record", type=Path)
    parser.add_argument("--require-workflow", action="store_true")
    parser.add_argument("--require-preservation", action="store_true", help="Require a locked pre/post preservation comparison for Make It Pop")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--brief-validation", type=Path)
    parser.add_argument("--inspect", type=Path, action="append", default=[])
    parser.add_argument("--critic", type=Path)
    parser.add_argument("--ai-tells", type=Path)
    parser.add_argument("--copy-lint", type=Path)
    parser.add_argument("--functional", type=Path)
    parser.add_argument("--signature-proof", type=Path)
    parser.add_argument("--experience-review", type=Path)
    parser.add_argument("--waivers", type=Path)
    parser.add_argument("--critic-threshold", type=float, default=9.0)
    parser.add_argument("--overflow-tolerance-px", type=float, default=2.0)
    parser.add_argument("--require-brief", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-inspect", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-critic", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-functional", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-signature-proof", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--require-experience-review", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json-out", type=Path)
    return parser.parse_args()


def read_json(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not read {label} {path}: {exc}") from exc


def add_missing(issues: list[Issue], code: str, message: str, required: bool) -> None:
    if required:
        issues.append(Issue(code, "fail", message, "gate-config"))


def count_evidence(report: dict[str, Any], key: str) -> int:
    counts = report.get("counts", {})
    value = counts.get(key)
    if isinstance(value, (int, float)):
        return int(value)
    evidence = report.get("evidence", {}).get(key, [])
    return len(evidence) if isinstance(evidence, list) else 0


def inspect_issues(paths: Iterable[Path], tolerance: float) -> list[Issue]:
    issues: list[Issue] = []
    for path in paths:
        data = read_json(path, "inspection report")
        reports = data.get("reports", []) if isinstance(data, dict) else []
        if not isinstance(reports, list):
            issues.append(Issue("web.inspect-invalid", "fail", "Inspection report has no reports array.", str(path)))
            continue
        for report in reports:
            if not isinstance(report, dict):
                continue
            label = f"{report.get('name', 'viewport')}/{report.get('theme', 'theme')}"
            document = report.get("document", {})
            overflow = document.get("horizontal_overflow_px", 0)
            if isinstance(overflow, (int, float)) and float(overflow) > tolerance:
                issues.append(Issue("web.horizontal-overflow", "fail", f"{label} document overflows horizontally by {overflow}px.", str(path), {"viewport": label, "pixels": overflow}))

            checks = [
                ("horizontal_overflow_elements", "web.overflow-elements", "Visible elements extend outside the viewport."),
                ("clipped_text", "web.clipped-text", "Likely clipped visible text was detected."),
                ("missing_alt", "web.missing-alt", "Rendered image elements are missing alt attributes."),
                ("unnamed_interactive", "web.unnamed-interactive", "Interactive controls lack detectable accessible names."),
                ("low_contrast_text", "web.low-contrast", "Approximate text contrast falls below the configured threshold."),
            ]
            for key, code, message in checks:
                count = count_evidence(report, key)
                if count > 0:
                    sample = report.get("evidence", {}).get(key, [])
                    if isinstance(sample, list):
                        sample = sample[:5]
                    issues.append(Issue(code, "fail", f"{label}: {message} ({count} reported).", str(path), {"viewport": label, "count": count, "sample": sample}))
    return issues


def brief_issues(path: Path | None, required: bool) -> list[Issue]:
    if path is None:
        issues: list[Issue] = []
        add_missing(issues, "brief.missing", "Brief validation evidence is missing.", required)
        return issues
    data = read_json(path, "brief validation")
    errors = data.get("errors", []) if isinstance(data, dict) else []
    warnings = data.get("warnings", []) if isinstance(data, dict) else []
    issues = [Issue("brief.errors", "fail", str(error), str(path)) for error in errors]
    issues += [Issue("brief.warnings", "warn", str(warning), str(path)) for warning in warnings]
    return issues


def critic_issues(path: Path | None, required: bool, threshold: float) -> tuple[list[Issue], float | None]:
    if path is None:
        issues: list[Issue] = []
        add_missing(issues, "critic.missing", "Visual critic evidence is missing.", required)
        return issues, None
    data = read_json(path, "critic report")
    if not isinstance(data, dict):
        return [Issue("critic.invalid", "fail", "Critic report root is not an object.", str(path))], None
    score = data.get("overall_score")
    if not isinstance(score, (int, float)) or not 0 <= float(score) <= 10:
        return [Issue("critic.invalid", "fail", "Critic report has no valid 0-10 overall_score.", str(path))], None
    issues: list[Issue] = []
    score_value = float(score)
    if score_value < threshold:
        issues.append(Issue("critic.score", "fail", f"Critic score {score_value:.2f} is below threshold {threshold:.2f}.", str(path), {"score": score_value, "threshold": threshold}))
    gaps = data.get("top_gaps", [])
    if isinstance(gaps, list):
        for gap in gaps:
            if not isinstance(gap, dict):
                continue
            severity = str(gap.get("severity", "")).lower()
            if severity in SEVERE_GAPS:
                issues.append(Issue("critic.severe-gap", "fail", f"Unresolved {severity} critic gap: {gap.get('gap', 'unspecified gap')}", str(path), gap))
    return issues, score_value


def functional_issues(path: Path | None, required: bool) -> tuple[list[Issue], int, int]:
    if path is None:
        issues: list[Issue] = []
        add_missing(issues, "functional.missing", "Functional check evidence is missing.", required)
        return issues, 0, 0
    data = read_json(path, "functional report")
    checks = data.get("checks", []) if isinstance(data, dict) else []
    if not isinstance(checks, list):
        return [Issue("functional.invalid", "fail", "Functional report has no checks array.", str(path))], 0, 0
    issues: list[Issue] = []
    passed = 0
    for check in checks:
        if not isinstance(check, dict):
            continue
        status = str(check.get("status", "")).casefold()
        if status in PASS_STATUSES:
            passed += 1
        else:
            issues.append(Issue("functional.failure", "fail", f"Functional check failed: {check.get('id', 'unnamed-check')} ({status or 'missing status'}).", str(path), check))
    return issues, passed, len(checks)


def signature_proof_issues(path: Path | None, required: bool) -> list[Issue]:
    if path is None:
        issues: list[Issue] = []
        add_missing(issues, "signature-proof.missing", "Signature-experience proof is missing.", required)
        return issues
    data = read_json(path, "signature-experience proof")
    if not isinstance(data, dict):
        return [Issue("signature-proof.invalid", "fail", "Signature-experience proof root is not an object.", str(path))]
    if str(data.get("status", "")).casefold() not in PASS_STATUSES:
        return [Issue("signature-proof.failed", "fail", "Signature-experience proof did not pass.", str(path), data)]
    for field in ("experience_promise", "defining_moment"):
        if not str(data.get(field, "")).strip():
            return [Issue("signature-proof.invalid", "fail", f"Signature-experience proof is missing {field}.", str(path), data)]
    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        return [Issue("signature-proof.invalid", "fail", "Signature-experience proof needs at least one evidence location.", str(path), data)]
    if data.get("temporal_evidence_required") and not data.get("temporal_evidence"):
        return [Issue("signature-proof.temporal-missing", "fail", "Signature experience requires temporal evidence but none was supplied.", str(path), data)]
    return []


def experience_review_issues(path: Path | None, required: bool) -> list[Issue]:
    """Validate the evidence contract for an expanded experience review.

    This checks the supplied evidence shape and consistency only; it cannot
    inspect the aesthetic quality of the referenced renders or archives.
    """
    if path is None:
        issues: list[Issue] = []
        add_missing(issues, "experience-review.missing", "Experience review evidence is missing.", required)
        return issues

    data = read_json(path, "experience review")
    if not isinstance(data, dict):
        return [Issue("experience-review.invalid", "fail", "Experience review root is not an object.", str(path))]

    issues: list[Issue] = []

    status = data.get("status")
    if not isinstance(status, str) or status not in {"pass", "fail", "unresolved"}:
        issues.append(Issue("experience-review.status", "fail", "Experience review status must be pass, fail, or unresolved.", str(path), {"status": status}))
    elif status != "pass":
        issues.append(Issue("experience-review.status", "fail", f"Experience review did not pass ({status}).", str(path), {"status": status}))

    def require_string_list(field: str, nonempty: bool = True) -> None:
        value = data.get(field)
        valid = isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
        if valid and nonempty and not value:
            valid = False
        if not valid:
            qualifier = "a nonempty list of strings" if nonempty else "a list of strings"
            issues.append(Issue(f"experience-review.{field}", "fail", f"Experience review requires {field} as {qualifier}.", str(path), {field: value}))

    def require_string(field: str) -> None:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            issues.append(Issue(f"experience-review.{field}", "fail", f"Experience review requires {field} as a nonempty string.", str(path), {field: value}))

    def require_bool(field: str) -> bool:
        value = data.get(field)
        if not isinstance(value, bool):
            issues.append(Issue(f"experience-review.{field}", "fail", f"Experience review requires {field} as a boolean.", str(path), {field: value}))
            return False
        return value

    require_string_list("composition_evidence")
    require_string_list("craft_evidence")
    require_string("baseline_archive")
    require_string("candidate_archive")
    matching_context = require_bool("matching_context")
    if isinstance(data.get("matching_context"), bool) and not matching_context:
        issues.append(Issue("experience-review.mismatched", "fail", "Baseline and candidate archives do not share matching context.", str(path), {"matching_context": matching_context}))
    require_string_list("protected_quality_regressions", nonempty=False)
    if isinstance(data.get("protected_quality_regressions"), list) and data["protected_quality_regressions"]:
        issues.append(Issue("experience-review.regressions", "fail", "Protected quality regressions were reported.", str(path), {"protected_quality_regressions": data["protected_quality_regressions"]}))
    require_string_list("rendered_evidence")

    protected = data.get("protected_qualities")
    if protected is None:
        if required:
            issues.append(Issue("experience-review.protected_qualities", "fail", "Required experience review must include protected_qualities.", str(path)))
    elif not isinstance(protected, list) or not protected:
        issues.append(Issue("experience-review.protected_qualities", "fail", "protected_qualities must be a nonempty list.", str(path), {"protected_qualities": protected}))
    else:
        for quality in protected:
            if not isinstance(quality, dict):
                issues.append(Issue("experience-review.protected_qualities", "fail", "Each protected quality must be an object.", str(path), {"quality": quality}))
                continue
            name = quality.get("name")
            outcome = quality.get("status")
            evidence = quality.get("evidence")
            if not isinstance(name, str) or not name.strip() or outcome not in {"preserved", "regressed", "unverified"}:
                issues.append(Issue("experience-review.protected_qualities", "fail", "Each protected quality needs a name and status preserved, regressed, or unverified.", str(path), {"quality": quality}))
            if not isinstance(evidence, list) or not evidence or not all(isinstance(item, str) and item.strip() for item in evidence):
                issues.append(Issue("experience-review.protected_qualities", "fail", "Each protected quality needs nonempty string evidence.", str(path), {"quality": quality}))
            if outcome != "preserved":
                issues.append(Issue("experience-review.protected-quality", "fail", f"Protected quality is {outcome or 'unresolved'}.", str(path), {"quality": quality}))

    temporal_required = require_bool("temporal_required")
    if temporal_required:
        require_string_list("temporal_evidence")
    elif "temporal_evidence" in data:
        require_string_list("temporal_evidence", nonempty=False)

    audio_required = require_bool("audio_required")
    if audio_required:
        require_string_list("listening_evidence")
    elif "listening_evidence" in data:
        require_string_list("listening_evidence", nonempty=False)
    return issues


def advisory_issues(ai_path: Path | None, copy_path: Path | None) -> list[Issue]:
    issues: list[Issue] = []
    if ai_path:
        data = read_json(ai_path, "AI-tell audit")
        clusters = data.get("clusters", []) if isinstance(data, dict) else []
        for cluster in clusters if isinstance(clusters, list) else []:
            if isinstance(cluster, dict):
                issues.append(Issue("ai-tells.cluster", "warn", f"AI-tell cluster needs review: {cluster.get('id', 'unnamed')}", str(ai_path), cluster))
    if copy_path:
        data = read_json(copy_path, "copy lint")
        summary = data.get("summary", {}) if isinstance(data, dict) else {}
        findings = summary.get("findings", 0)
        duplicates = summary.get("duplicate_groups", 0)
        if isinstance(findings, (int, float)) and findings > 0:
            issues.append(Issue("copy.findings", "warn", f"Copy lint has {int(findings)} unresolved review signals.", str(copy_path), {"count": int(findings), "by_signal": summary.get("by_signal", {})}))
        if isinstance(duplicates, (int, float)) and duplicates > 0:
            issues.append(Issue("copy.duplicates", "warn", f"Copy inventory has {int(duplicates)} duplicate groups to review.", str(copy_path), {"count": int(duplicates)}))
    return issues


def load_waivers(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    data = read_json(path, "waiver file")
    waivers = data.get("waivers", []) if isinstance(data, dict) else []
    return [item for item in waivers if isinstance(item, dict)] if isinstance(waivers, list) else []


def apply_waivers(issues: list[Issue], waivers: list[dict[str, Any]]) -> None:
    for issue in issues:
        for waiver in waivers:
            accepted = str(waiver.get("disposition", "")).casefold() in {"accepted", "accept", "waived"}
            complete = all(str(waiver.get(key, "")).strip() for key in ("code", "rationale", "owner"))
            if waiver.get("code") == issue.code and accepted and complete:
                issue.waived = True
                issue.waiver = waiver
                break


def status_for(issues: list[Issue], strict: bool) -> str:
    active = [issue for issue in issues if not issue.waived]
    if any(issue.level == "fail" for issue in active):
        return "FAIL"
    if strict and any(issue.level == "warn" for issue in active):
        return "FAIL"
    if any(issue.level == "warn" for issue in active) or any(issue.waived for issue in issues):
        return "CONDITIONAL"
    return "PASS"


def markdown_report(result: dict[str, Any]) -> str:
    delivery_stage = result.get("delivery_stage")
    stage_note = (f"**Delivery stage:** {delivery_stage}. This is not production readiness."
                  if delivery_stage in {"concept", "prototype"}
                  else f"**Delivery stage:** {delivery_stage or 'not declared (legacy record)'}")
    lines = [
        "# Production design gate",
        "",
        f"**Status:** {result['status']}",
        stage_note,
        f"**Critic score:** {result['critic_score'] if result['critic_score'] is not None else 'not supplied'}",
        f"**Functional checks:** {result['functional']['passed']}/{result['functional']['total']} passed",
        "",
        "## Summary",
        "",
        f"- Active blockers: {result['summary']['active_failures']}",
        f"- Active warnings: {result['summary']['active_warnings']}",
        f"- Waived issues: {result['summary']['waived']}",
        "",
    ]
    active = [issue for issue in result["issues"] if not issue["waived"]]
    waived = [issue for issue in result["issues"] if issue["waived"]]
    lines += ["## Active issues", ""]
    if active:
        for issue in active:
            lines.append(f"- **{issue['level'].upper()} · `{issue['code']}`:** {issue['message']} _({issue['source']})_")
    else:
        lines.append("- None.")
    lines += ["", "## Waived issues", ""]
    if waived:
        for issue in waived:
            waiver = issue.get("waiver") or {}
            lines.append(f"- **`{issue['code']}`:** {issue['message']} — accepted by {waiver.get('owner')} because {waiver.get('rationale')}")
    else:
        lines.append("- None.")
    lines += [
        "",
        "## Required human check",
        "",
        "Inspect the latest renders directly against the design brief or established system. The deterministic result does not prove visual quality, complete accessibility, or pixel-perfect fidelity.",
        "",
    ]
    return "\n".join(lines)


def workflow_issues(path: Path | None, required: bool, project: Path | None) -> tuple[list[Issue], str | None]:
    if path is None:
        return ([Issue("workflow.missing", "fail", "Required workflow record is missing.", "workflow")] if required else []), None
    record = read_json(path, "workflow record")
    helper = Path(__file__).resolve().parents[2] / "xenia-discovery" / "scripts" / "discovery_tool.py"
    spec = importlib.util.spec_from_file_location("xenia_workflow", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    w = record.get("workflow") if isinstance(record, dict) else None
    result = module.validate_workflow(w, True, project if project is not None else path.parent)
    issues = [Issue("workflow.invalid", "fail", message, str(path)) for message in result["errors"]]
    issues += [Issue("workflow.limitation", "warn", message, str(path)) for message in result["warnings"]]
    return issues, w.get("delivery_stage") if isinstance(w, dict) else None


def preservation_issues(path: Path | None, required: bool, project: Path | None) -> list[Issue]:
    """Recompute preservation, including hashes and pixels; never trust a PASS receipt."""
    if path is None:
        return [Issue("preservation.failure", "fail", "Preservation requires a workflow record.", "preservation")] if required else []
    try:
        helper = Path(__file__).with_name("preservation.py")
        spec = importlib.util.spec_from_file_location("xenia_preservation", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.verify_run(module.load(path), project if project is not None else path.parent, required)
        return [Issue("preservation.failure", "fail", message, str(path)) for message in result["errors"]]
    except (OSError, ValueError, TypeError, ImportError) as exc:
        return [Issue("preservation.failure", "fail", str(exc), str(path))]


def main() -> int:
    args = parse_args()
    if not 0 <= args.critic_threshold <= 10:
        raise SystemExit("--critic-threshold must be between 0 and 10")
    if args.overflow_tolerance_px < 0:
        raise SystemExit("--overflow-tolerance-px must be >= 0")

    issues: list[Issue] = []
    issues.extend(brief_issues(args.brief_validation, args.require_brief))
    if args.inspect:
        issues.extend(inspect_issues(args.inspect, args.overflow_tolerance_px))
    else:
        add_missing(issues, "web.inspect-missing", "Runtime web inspection evidence is missing.", args.require_inspect)
    critic_findings, critic_score = critic_issues(args.critic, args.require_critic, args.critic_threshold)
    issues.extend(critic_findings)
    functional_findings, functional_passed, functional_total = functional_issues(args.functional, args.require_functional)
    issues.extend(functional_findings)
    issues.extend(signature_proof_issues(args.signature_proof, args.require_signature_proof))
    issues.extend(experience_review_issues(args.experience_review, args.require_experience_review))
    issues.extend(advisory_issues(args.ai_tells, args.copy_lint))

    waivers = load_waivers(args.waivers)
    apply_waivers(issues, waivers)
    issues.extend(preservation_issues(args.workflow_record, args.require_preservation, args.project))
    workflow_findings, delivery_stage = workflow_issues(args.workflow_record, args.require_workflow, args.project)
    issues.extend(workflow_findings)  # Integrity failures cannot be waived into verified approval.
    status = status_for(issues, args.strict)
    active = [issue for issue in issues if not issue.waived]
    result = {
        "schema_version": 1,
        "kind": "xenia-production-gate",
        "delivery_stage": delivery_stage,
        "status": status,
        "strict": args.strict,
        "critic_score": critic_score,
        "critic_threshold": args.critic_threshold,
        "functional": {"passed": functional_passed, "total": functional_total},
        "summary": {
            "active_failures": sum(1 for issue in active if issue.level == "fail"),
            "active_warnings": sum(1 for issue in active if issue.level == "warn"),
            "waived": sum(1 for issue in issues if issue.waived),
            "by_code": dict(sorted(Counter(issue.code for issue in issues).items())),
        },
        "issues": [issue.as_dict() for issue in issues],
        "limitations": [
            "Machine-readable evidence does not replace direct render review.",
            "Runtime contrast and clipping checks can produce false positives and should be verified before waiver.",
            "PASS does not claim complete accessibility, browser coverage, or pixel-perfect fidelity.",
        ],
    }

    markdown = markdown_report(result)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(markdown, encoding="utf-8")
    else:
        sys.stdout.write(markdown)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if status != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())