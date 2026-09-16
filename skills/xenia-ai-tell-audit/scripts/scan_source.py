#!/usr/bin/env python3
"""Scan source files for review signals commonly associated with generic AI design.

This is a heuristic evidence collector, not an authorship detector.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class Evidence:
    signal_id: str
    category: str
    severity: str
    description: str
    file: str
    line: int
    column: int
    excerpt: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "signal_id": self.signal_id,
            "category": self.category,
            "severity": self.severity,
            "description": self.description,
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "excerpt": self.excerpt,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect source-backed AI-design-tell signals; never estimates authorship."
    )
    parser.add_argument("path", nargs="?", default=".", help="File or directory to scan")
    parser.add_argument(
        "--config",
        default=str(Path(__file__).resolve().parents[1] / "assets" / "signals.json"),
        help="Signal configuration JSON",
    )
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--out", help="Write output to a file instead of stdout")
    parser.add_argument(
        "--max-evidence-per-signal", type=int, default=25, help="Bound report size"
    )
    parser.add_argument(
        "--fail-severity",
        choices=("none", "low", "medium", "high"),
        default="none",
        help="Exit 2 when a signal or cluster at this severity or higher exists",
    )
    return parser.parse_args()


def load_config(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not load config {path}: {exc}") from exc
    if not isinstance(data.get("signals"), list):
        raise SystemExit("Config must contain a signals array")
    return data


def iter_files(root: Path, extensions: set[str], excluded: set[str]) -> Iterable[Path]:
    if root.is_file():
        if root.suffix.lower() in extensions:
            yield root
        return
    if not root.exists():
        raise SystemExit(f"Path does not exist: {root}")
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in excluded]
        base = Path(current)
        for name in files:
            path = base / name
            if path.suffix.lower() in extensions:
                yield path


def one_line_excerpt(line: str, start: int, width: int = 180) -> str:
    clean = " ".join(line.strip().split())
    if len(clean) <= width:
        return clean
    relative = min(max(start - max((width - 30) // 2, 0), 0), max(len(clean) - width, 0))
    excerpt = clean[relative : relative + width]
    return ("…" if relative else "") + excerpt + ("…" if relative + width < len(clean) else "")


def scan(
    root: Path, config: dict[str, Any], max_evidence: int
) -> dict[str, Any]:
    extensions = {str(v).lower() for v in config.get("source_extensions", [])}
    excluded = {str(v) for v in config.get("exclude_directories", [])}
    signal_specs = config["signals"]
    aggregate_specs = config.get("aggregate_rules", [])

    compiled: list[tuple[dict[str, Any], re.Pattern[str]]] = []
    aggregate_compiled: list[tuple[dict[str, Any], re.Pattern[str]]] = []
    try:
        for spec in signal_specs:
            compiled.append((spec, re.compile(spec["pattern"], re.IGNORECASE)))
        for spec in aggregate_specs:
            aggregate_compiled.append((spec, re.compile(spec["pattern"], re.IGNORECASE)))
    except (KeyError, re.error) as exc:
        raise SystemExit(f"Invalid signal config: {exc}") from exc

    evidence: list[Evidence] = []
    signal_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    aggregate_counts: Counter[str] = Counter()
    aggregate_examples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    files_scanned = 0
    bytes_scanned = 0

    display_root = root if root.is_dir() else root.parent
    for path in sorted(iter_files(root, extensions, excluded)):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files_scanned += 1
        bytes_scanned += len(text.encode("utf-8", errors="replace"))
        try:
            rel = str(path.relative_to(display_root))
        except ValueError:
            rel = str(path)

        for line_number, line in enumerate(text.splitlines(), start=1):
            for spec, regex in compiled:
                for match in regex.finditer(line):
                    sid = str(spec["id"])
                    signal_counts[sid] += 1
                    category_counts[str(spec.get("category", "uncategorized"))] += 1
                    if sum(1 for item in evidence if item.signal_id == sid) < max_evidence:
                        evidence.append(
                            Evidence(
                                signal_id=sid,
                                category=str(spec.get("category", "uncategorized")),
                                severity=str(spec.get("severity", "low")),
                                description=str(spec.get("description", "")),
                                file=rel,
                                line=line_number,
                                column=match.start() + 1,
                                excerpt=one_line_excerpt(line, match.start()),
                            )
                        )
            for spec, regex in aggregate_compiled:
                for match in regex.finditer(line):
                    sid = str(spec["id"])
                    aggregate_counts[sid] += 1
                    if len(aggregate_examples[sid]) < max_evidence:
                        aggregate_examples[sid].append(
                            {
                                "file": rel,
                                "line": line_number,
                                "column": match.start() + 1,
                                "excerpt": one_line_excerpt(line, match.start()),
                            }
                        )

    signals_by_id = {str(s["id"]): s for s in signal_specs}
    observed_signal_ids = {sid for sid, count in signal_counts.items() if count > 0}

    aggregate_findings: list[dict[str, Any]] = []
    for spec in aggregate_specs:
        sid = str(spec["id"])
        count = aggregate_counts[sid]
        minimum = int(spec.get("minimum_matches", 1))
        if count >= minimum:
            aggregate_findings.append(
                {
                    "id": sid,
                    "category": spec.get("category", "uncategorized"),
                    "severity": spec.get("severity", "low"),
                    "description": spec.get("description", ""),
                    "count": count,
                    "minimum_matches": minimum,
                    "evidence": aggregate_examples[sid],
                }
            )

    clusters: list[dict[str, Any]] = []
    for rule in config.get("cluster_rules", []):
        members = [sid for sid in rule.get("requires_any", []) if sid in observed_signal_ids]
        minimum = int(rule.get("minimum_distinct", len(rule.get("requires_any", []))))
        if len(members) >= minimum:
            clusters.append(
                {
                    "id": rule.get("id"),
                    "severity": rule.get("severity", "medium"),
                    "description": rule.get("description", ""),
                    "matched_signals": members,
                    "minimum_distinct": minimum,
                }
            )

    summaries = []
    for sid, count in sorted(signal_counts.items(), key=lambda item: (-item[1], item[0])):
        spec = signals_by_id[sid]
        summaries.append(
            {
                "id": sid,
                "category": spec.get("category", "uncategorized"),
                "severity": spec.get("severity", "low"),
                "description": spec.get("description", ""),
                "count": count,
            }
        )

    return {
        "schema_version": 1,
        "kind": "ai-tell-review-signals",
        "authorship_inference": "not-performed",
        "root": str(root.resolve()),
        "summary": {
            "files_scanned": files_scanned,
            "bytes_scanned": bytes_scanned,
            "distinct_signals": len(summaries),
            "total_signal_matches": sum(signal_counts.values()),
            "aggregate_findings": len(aggregate_findings),
            "clusters": len(clusters),
            "category_matches": dict(sorted(category_counts.items())),
        },
        "signals": summaries,
        "aggregate_findings": aggregate_findings,
        "clusters": clusters,
        "evidence": [item.as_dict() for item in evidence],
        "interpretation": "Review signals in context. Do not treat this report as an AI detector or automatic removal list.",
    }


def render_text(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "AI-tell audit signals (not an authorship detector)",
        f"Files: {summary['files_scanned']} | Matches: {summary['total_signal_matches']} | Clusters: {summary['clusters']}",
        "",
    ]
    if report["clusters"]:
        lines.append("Clusters:")
        for cluster in report["clusters"]:
            lines.append(
                f"- [{cluster['severity']}] {cluster['id']}: {', '.join(cluster['matched_signals'])}"
            )
        lines.append("")
    if report["signals"]:
        lines.append("Signals:")
        for signal in report["signals"]:
            lines.append(
                f"- [{signal['severity']}] {signal['id']}: {signal['count']} — {signal['description']}"
            )
    else:
        lines.append("No configured source signals found.")
    if report["aggregate_findings"]:
        lines.append("")
        lines.append("Aggregate findings:")
        for finding in report["aggregate_findings"]:
            lines.append(
                f"- [{finding['severity']}] {finding['id']}: {finding['count']} matches"
            )
    return "\n".join(lines) + "\n"


def should_fail(report: dict[str, Any], threshold: str) -> bool:
    if threshold == "none":
        return False
    rank = {"low": 1, "medium": 2, "high": 3}
    limit = rank[threshold]
    severities = [item.get("severity", "low") for item in report["signals"]]
    severities += [item.get("severity", "low") for item in report["aggregate_findings"]]
    severities += [item.get("severity", "low") for item in report["clusters"]]
    return any(rank.get(str(value), 0) >= limit for value in severities)


def main() -> int:
    args = parse_args()
    if args.max_evidence_per_signal < 0:
        raise SystemExit("--max-evidence-per-signal must be >= 0")
    config = load_config(Path(args.config))
    report = scan(Path(args.path), config, args.max_evidence_per_signal)
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_text(report)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 2 if should_fail(report, args.fail_severity) else 0


if __name__ == "__main__":
    raise SystemExit(main())
