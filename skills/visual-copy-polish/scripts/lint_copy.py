#!/usr/bin/env python3
"""Extract and lint visible-ish copy without rewriting or inventing product claims."""
from __future__ import annotations

import argparse
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass
class CopyItem:
    source: str
    locator: str
    text: str
    kind: str

    def as_dict(self) -> dict[str, str]:
        return {
            "source": self.source,
            "locator": self.locator,
            "text": self.text,
            "kind": self.kind,
        }


class VisibleHTMLParser(HTMLParser):
    HIDDEN = {"script", "style", "template", "noscript", "svg"}
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    COPY_ATTRS = {"aria-label", "alt", "placeholder", "title"}

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=True)
        self.source = source
        self.hidden_depth = 0
        self.stack: list[str] = []
        self.items: list[CopyItem] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag not in self.VOID:
            self.stack.append(tag)
        if tag in self.HIDDEN:
            self.hidden_depth += 1
        for name, value in attrs:
            if value and name.lower() in self.COPY_ATTRS:
                line, column = self.getpos()
                self.items.append(
                    CopyItem(self.source, f"line {line}:{column + 1} <{tag}>[{name}]", normalize(value), "attribute")
                )

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        for name, value in attrs:
            if value and name.lower() in self.COPY_ATTRS:
                line, column = self.getpos()
                self.items.append(CopyItem(self.source, f"line {line}:{column + 1} <{tag}>[{name}]", normalize(value), "attribute"))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.HIDDEN and self.hidden_depth:
            self.hidden_depth -= 1
        if self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        text = normalize(data)
        if self.hidden_depth == 0 and is_copy_candidate(text):
            tag = self.stack[-1] if self.stack else "document"
            line, column = self.getpos()
            self.items.append(CopyItem(self.source, f"line {line}:{column + 1} <{tag}>", text, "text"))


def normalize(value: str) -> str:
    return " ".join(html.unescape(value).strip().split())


def is_copy_candidate(value: str) -> bool:
    if not value or len(value) < 2:
        return False
    if not re.search(r"[A-Za-z]", value):
        return False
    if re.fullmatch(r"[A-Za-z0-9_./:@#${}()\[\],;=+*?!&|<>\\ -]+", value):
        # Continue; UI strings also fit this. Reject obvious code below.
        pass
    code_markers = ("=>", "function ", "const ", "let ", "import ", "export ", "className=", "var(")
    return not any(marker in value for marker in code_markers)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract and lint visible copy; never auto-rewrites it.")
    parser.add_argument("paths", nargs="*", help="Files/directories; reads stdin when omitted")
    parser.add_argument(
        "--config",
        default=str(Path(__file__).resolve().parents[1] / "assets" / "copy-signals.json"),
    )
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--out")
    parser.add_argument("--max-ui-length", type=int, default=120)
    parser.add_argument("--duplicate-threshold", type=int, default=2)
    parser.add_argument("--include-code-strings", action="store_true")
    return parser.parse_args()


def load_config(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not load config {path}: {exc}") from exc


def iter_files(paths: list[Path], extensions: set[str], excludes: set[str]) -> Iterable[Path]:
    for root in paths:
        if root.is_file():
            if root.suffix.lower() in extensions:
                yield root
            continue
        if not root.exists():
            raise SystemExit(f"Path does not exist: {root}")
        for current, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in excludes]
            for name in files:
                path = Path(current) / name
                if path.suffix.lower() in extensions:
                    yield path




def extract_runtime_inventory(value: dict[str, Any], source: str) -> list[CopyItem]:
    items: list[CopyItem] = []
    for index, entry in enumerate(value.get("items", [])):
        if not isinstance(entry, dict):
            continue
        text = normalize(str(entry.get("text", "")))
        if not is_copy_candidate(text):
            continue
        locator = str(entry.get("selector") or entry.get("locator") or f"$.items[{index}]")
        kind = str(entry.get("kind") or "runtime-text")
        items.append(CopyItem(source, locator, text, kind))
    return items


def extract_json(value: Any, source: str, locator: str = "$") -> list[CopyItem]:
    items: list[CopyItem] = []
    if isinstance(value, str):
        text = normalize(value)
        if is_copy_candidate(text):
            items.append(CopyItem(source, locator, text, "json-string"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            items.extend(extract_json(child, source, f"{locator}[{index}]"))
    elif isinstance(value, dict):
        for key, child in value.items():
            safe_key = json.dumps(str(key))
            items.extend(extract_json(child, source, f"{locator}[{safe_key}]"))
    return items


def extract_markdown(text: str, source: str) -> list[CopyItem]:
    items: list[CopyItem] = []
    in_fence = False
    for number, raw in enumerate(text.splitlines(), start=1):
        if raw.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", raw)
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"^\s{0,3}(?:#{1,6}|[-*+] |\d+[.)] |>)\s*", "", line)
        line = re.sub(r"[`*_~]", "", line)
        value = normalize(line)
        if is_copy_candidate(value):
            items.append(CopyItem(source, f"line {number}", value, "markdown"))
    return items


def extract_code_strings(text: str, source: str) -> list[CopyItem]:
    items: list[CopyItem] = []
    # JSX/HTML-like text nodes.
    for match in re.finditer(r">\s*([^<>{}\n][^<>{}\n]*?)\s*<", text):
        value = normalize(match.group(1))
        if is_copy_candidate(value):
            line = text.count("\n", 0, match.start()) + 1
            items.append(CopyItem(source, f"line {line}", value, "markup-text"))
    # High-confidence visible attributes.
    attr_re = re.compile(
        r"\b(?:aria-label|alt|placeholder|title|label)\s*=\s*(?:\{\s*)?([\"'])(.*?)\1",
        re.IGNORECASE | re.DOTALL,
    )
    for match in attr_re.finditer(text):
        value = normalize(match.group(2))
        if is_copy_candidate(value):
            line = text.count("\n", 0, match.start()) + 1
            items.append(CopyItem(source, f"line {line}", value, "attribute"))
    return items


def extract_file(path: Path, include_code_strings: bool) -> list[CopyItem]:
    text = path.read_text(encoding="utf-8", errors="replace")
    source = str(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            value = json.loads(text)
            if isinstance(value, dict) and value.get("kind") == "web-runtime-copy-inventory" and isinstance(value.get("items"), list):
                return extract_runtime_inventory(value, source)
            return extract_json(value, source)
        except json.JSONDecodeError:
            return [CopyItem(source, "file", normalize(text), "text")] if is_copy_candidate(normalize(text)) else []
    if suffix in {".html", ".htm"}:
        parser = VisibleHTMLParser(source)
        parser.feed(text)
        return parser.items
    if suffix in {".md", ".mdx", ".txt"}:
        return extract_markdown(text, source)
    if include_code_strings or suffix in {".jsx", ".tsx", ".vue", ".svelte", ".astro"}:
        return extract_code_strings(text, source)
    return []


def title_case_ratio(text: str) -> float:
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", text)
    if len(words) < 4:
        return 0.0
    title = sum(1 for word in words if word[0].isupper() and not word.isupper())
    return title / len(words)


def lint(items: list[CopyItem], config: dict[str, Any], max_length: int, duplicate_threshold: int) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    compiled = []
    for spec in config.get("phrase_signals", []):
        try:
            compiled.append((spec, re.compile(spec["pattern"], re.IGNORECASE)))
        except (KeyError, re.error) as exc:
            raise SystemExit(f"Invalid copy signal: {exc}") from exc

    weak_ctas = {normalize(v).casefold() for v in config.get("weak_ctas", [])}
    generic_headings = {normalize(v).casefold() for v in config.get("generic_headings", [])}

    for index, item in enumerate(items):
        text = item.text
        for spec, regex in compiled:
            if regex.search(text):
                findings.append(
                    {
                        "id": spec["id"],
                        "severity": spec.get("severity", "low"),
                        "description": spec.get("description", ""),
                        "item_index": index,
                        **item.as_dict(),
                    }
                )
        folded = text.casefold().strip(" .!?:;…")
        if folded in weak_ctas:
            findings.append(
                {
                    "id": "weak-cta",
                    "severity": "low",
                    "description": "Generic action label; specify the destination or result when context permits.",
                    "item_index": index,
                    **item.as_dict(),
                }
            )
        if folded in generic_headings:
            findings.append(
                {
                    "id": "generic-heading",
                    "severity": "medium",
                    "description": "Interchangeable heading; name the product-specific idea.",
                    "item_index": index,
                    **item.as_dict(),
                }
            )
        if len(text) > max_length:
            findings.append(
                {
                    "id": "long-ui-string",
                    "severity": "low",
                    "description": f"String exceeds the configured {max_length}-character review threshold.",
                    "item_index": index,
                    "character_count": len(text),
                    **item.as_dict(),
                }
            )
        if title_case_ratio(text) >= 0.8 and len(re.findall(r"[A-Za-z]+", text)) >= 4:
            findings.append(
                {
                    "id": "title-case-saturation",
                    "severity": "low",
                    "description": "Most words are title-cased; verify this matches the voice and UI role.",
                    "item_index": index,
                    **item.as_dict(),
                }
            )

    normalized_counts = Counter(
        normalize(item.text).casefold() for item in items if len(normalize(item.text)) >= 4
    )
    duplicates = []
    for text, count in normalized_counts.most_common():
        if count >= duplicate_threshold:
            locations = [
                {"source": item.source, "locator": item.locator}
                for item in items
                if normalize(item.text).casefold() == text
            ]
            duplicates.append({"text": text, "count": count, "locations": locations})

    by_id = Counter(finding["id"] for finding in findings)
    by_severity = Counter(finding["severity"] for finding in findings)
    return {
        "schema_version": 1,
        "kind": "visual-copy-lint",
        "summary": {
            "items": len(items),
            "findings": len(findings),
            "duplicate_groups": len(duplicates),
            "by_signal": dict(sorted(by_id.items())),
            "by_severity": dict(sorted(by_severity.items())),
        },
        "items": [item.as_dict() for item in items],
        "findings": findings,
        "duplicates": duplicates,
        "interpretation": "Review signals only. Rewriting requires product facts and protected-copy constraints.",
    }


def render_text(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"Copy items: {summary['items']} | Findings: {summary['findings']} | Duplicate groups: {summary['duplicate_groups']}",
        "",
    ]
    for finding in report["findings"]:
        lines.append(
            f"- [{finding['severity']}] {finding['id']} — {finding['source']} {finding['locator']}: {finding['text']}"
        )
    if report["duplicates"]:
        lines.append("")
        lines.append("Duplicates:")
        for duplicate in report["duplicates"]:
            lines.append(f"- {duplicate['count']}× {duplicate['text']}")
    if not report["findings"] and not report["duplicates"]:
        lines.append("No configured copy signals found.")
    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    if args.max_ui_length < 1 or args.duplicate_threshold < 2:
        raise SystemExit("--max-ui-length must be positive and --duplicate-threshold must be >= 2")
    config = load_config(Path(args.config))
    extensions = {str(value).lower() for value in config.get("extensions", [])}
    excludes = {str(value) for value in config.get("exclude_directories", [])}

    items: list[CopyItem] = []
    if args.paths:
        paths = [Path(value) for value in args.paths]
        for path in sorted(set(iter_files(paths, extensions, excludes))):
            try:
                items.extend(extract_file(path, args.include_code_strings))
            except OSError:
                continue
    else:
        text = sys.stdin.read()
        items = extract_markdown(text, "stdin")

    # Remove exact duplicate extraction artifacts at the same location while preserving real repeated copy.
    unique: list[CopyItem] = []
    seen = set()
    for item in items:
        key = (item.source, item.locator, item.text, item.kind)
        if key not in seen:
            seen.add(key)
            unique.append(item)

    report = lint(unique, config, args.max_ui_length, args.duplicate_threshold)
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_text(report)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
