#!/usr/bin/env python3
"""Compile design evidence into a deterministic PASS / CONDITIONAL / FAIL report."""
from __future__ import annotations

import argparse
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
    parser.add_argument("--brief-validation", type=Path)
    parser.add_argument("--inspect", type=Path, action="append", default=[])
    parser.add_argument("--critic", type=Path)
    parser.add_argument("--ai-tells", type=Path)
    parser.add_argument("--copy-lint", type=Path)
    parser.add_argument("--functional", type=Path)
    parser.add_argument("--waivers", type=Path)
    parser.add_argument("--critic-threshold", type=float, default=9.0)
    parser.add_argument("--overflow-tolerance-px", type=float, default=2.0)
    parser.add_argument("--require-brief", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-inspect", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-critic", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--require-functional", action=argparse.BooleanOptionalAction, default=True)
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
    lines = [
        "# Production design gate",
        "",
        f"**Status:** {result['status']}",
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
    issues.extend(advisory_issues(args.ai_tells, args.copy_lint))

    waivers = load_waivers(args.waivers)
    apply_waivers(issues, waivers)
    status = status_for(issues, args.strict)
    active = [issue for issue in issues if not issue.waived]
    result = {
        "schema_version": 1,
        "kind": "production-design-gate",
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
