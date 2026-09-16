#!/usr/bin/env python3
"""Validate suite structure, Agent Skills metadata, links, JSON, and script syntax."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
SKILLS_ROOT = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


@dataclass
class Finding:
    level: str
    location: str
    message: str

    def line(self) -> str:
        return f"{self.level.upper():7} {self.location}: {self.message}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    parser.add_argument("--skip-script-syntax", action="store_true")
    return parser.parse_args()


def parse_frontmatter(text: str, location: str, findings: list[Finding]) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        findings.append(Finding("error", location, "missing opening YAML frontmatter delimiter"))
        return {}, text
    try:
        end = next(index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        findings.append(Finding("error", location, "missing closing YAML frontmatter delimiter"))
        return {}, text
    values: dict[str, str] = {}
    for line in lines[1:end]:
        if not line or line[0].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values, "\n".join(lines[end + 1 :])


def manifest_names(data: dict[str, Any]) -> list[str]:
    names = []
    for entry in data.get("skills", []):
        name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
        if isinstance(name, str):
            names.append(name)
    return names


def validate_markdown_links(path: Path, text: str, findings: list[Finding]) -> None:
    for raw in LINK_RE.findall(text):
        target = raw.strip().split(maxsplit=1)[0].strip("<>")
        target = target.split("#", 1)[0]
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        resolved = (path.parent / target).resolve()
        if not resolved.exists():
            findings.append(Finding("error", str(path.relative_to(ROOT)), f"broken relative link: {raw}"))


def validate_json_files(skill_dir: Path, findings: list[Finding]) -> None:
    for path in skill_dir.rglob("*.json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(Finding("error", str(path.relative_to(ROOT)), f"invalid JSON: {exc}"))


def run_syntax_checks(skill_dir: Path, findings: list[Finding]) -> None:
    for path in skill_dir.rglob("*.py"):
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode:
            findings.append(Finding("error", str(path.relative_to(ROOT)), f"Python syntax failed: {result.stderr.strip()}"))
        if path.read_text(encoding="utf-8", errors="replace").startswith("#!") and not os.access(path, os.X_OK):
            findings.append(Finding("warning", str(path.relative_to(ROOT)), "script has a shebang but is not executable"))
    node = shutil.which("node")
    for path in skill_dir.rglob("*.mjs"):
        if node:
            result = subprocess.run(
                [node, "--check", str(path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if result.returncode:
                findings.append(Finding("error", str(path.relative_to(ROOT)), f"Node syntax failed: {result.stderr.strip()}"))
        else:
            findings.append(Finding("warning", str(path.relative_to(ROOT)), "Node unavailable; skipped syntax check"))
        if path.read_text(encoding="utf-8", errors="replace").startswith("#!") and not os.access(path, os.X_OK):
            findings.append(Finding("warning", str(path.relative_to(ROOT)), "script has a shebang but is not executable"))


def validate_skill(name: str, primary: str, findings: list[Finding], skip_syntax: bool, invocation: dict | None = None) -> None:
    skill_dir = SKILLS_ROOT / name
    rel = str(skill_dir.relative_to(ROOT))
    if not skill_dir.is_dir():
        findings.append(Finding("error", rel, "manifest skill directory is missing"))
        return
    skill_path = skill_dir / "SKILL.md"
    if not skill_path.is_file():
        findings.append(Finding("error", rel, "SKILL.md is missing"))
        return
    text = skill_path.read_text(encoding="utf-8")
    frontmatter, _ = parse_frontmatter(text, str(skill_path.relative_to(ROOT)), findings)
    skill_name = frontmatter.get("name", "")
    description = frontmatter.get("description", "")
    if skill_name != name:
        findings.append(Finding("error", rel, f"frontmatter name {skill_name!r} does not match directory"))
    if not NAME_RE.fullmatch(skill_name):
        findings.append(Finding("error", rel, "skill name must use lowercase letters, numbers, and single hyphens"))
    if len(skill_name) > 64:
        findings.append(Finding("error", rel, "skill name exceeds 64 characters"))
    if not description:
        findings.append(Finding("error", rel, "description is required"))
    elif len(description) > 1024:
        findings.append(Finding("error", rel, "description exceeds 1024 characters"))
    if len(text.splitlines()) > 500:
        findings.append(Finding("warning", rel, f"SKILL.md has {len(text.splitlines())} lines; prefer progressive disclosure under 500"))
    validate_markdown_links(skill_path, text, findings)

    openai_path = skill_dir / "agents" / "openai.yaml"
    if not openai_path.is_file():
        findings.append(Finding("warning", rel, "agents/openai.yaml is missing"))
    else:
        openai_text = openai_path.read_text(encoding="utf-8")
        expected = "true" if (invocation or {}).get(name, name == primary) else "false"
        match = re.search(r"allow_implicit_invocation:\s*(true|false)", openai_text, re.IGNORECASE)
        if not match:
            findings.append(Finding("error", str(openai_path.relative_to(ROOT)), "allow_implicit_invocation is missing"))
        elif match.group(1).lower() != expected:
            findings.append(Finding("error", str(openai_path.relative_to(ROOT)), f"allow_implicit_invocation should be {expected}"))

    validate_json_files(skill_dir, findings)
    for md_path in skill_dir.rglob("*.md"):
        validate_markdown_links(md_path, md_path.read_text(encoding="utf-8"), findings)
    if not skip_syntax:
        run_syntax_checks(skill_dir, findings)


def main() -> int:
    args = parse_args()
    findings: list[Finding] = []
    try:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR manifest.json: {exc}", file=sys.stderr)
        return 2

    names = manifest_names(manifest)
    primary = str(manifest.get("primary_skill", ""))
    if not names:
        findings.append(Finding("error", "manifest.json", "skills array is empty or invalid"))
    if len(names) != len(set(names)):
        findings.append(Finding("error", "manifest.json", "skills array contains duplicates"))
    if primary not in names:
        findings.append(Finding("error", "manifest.json", "primary_skill is not in skills"))

    actual_dirs = sorted(path.name for path in SKILLS_ROOT.iterdir() if path.is_dir()) if SKILLS_ROOT.is_dir() else []
    extra = sorted(set(actual_dirs) - set(names))
    missing = sorted(set(names) - set(actual_dirs))
    for name in extra:
        findings.append(Finding("warning", f"skills/{name}", "directory is not listed in manifest"))
    for name in missing:
        findings.append(Finding("error", f"skills/{name}", "listed in manifest but directory is missing"))

    dependencies = manifest.get("dependencies", {})
    if not isinstance(dependencies, dict):
        findings.append(Finding("error", "manifest.json", "dependencies must be an object"))
    else:
        for owner, deps in dependencies.items():
            if owner not in names:
                findings.append(Finding("error", "manifest.json", f"dependency owner is unknown: {owner}"))
            if not isinstance(deps, list):
                findings.append(Finding("error", "manifest.json", f"dependencies for {owner} must be an array"))
                continue
            for dependency in deps:
                if dependency not in names:
                    findings.append(Finding("error", "manifest.json", f"{owner} references unknown dependency: {dependency}"))
                if dependency == owner:
                    findings.append(Finding("error", "manifest.json", f"{owner} depends on itself"))

    for name in names:
        validate_skill(name, primary, findings, args.skip_script_syntax, manifest.get("implicit_invocation", {}))

    # Root documentation links and installer syntax.
    for root_doc in (ROOT / "README.md", ROOT / "INSTALL.md", ROOT / "NOTICE.md"):
        if root_doc.is_file():
            validate_markdown_links(root_doc, root_doc.read_text(encoding="utf-8"), findings)
    if not args.skip_script_syntax:
        for script in (ROOT / "install.py", ROOT / "validate_suite.py"):
            result = subprocess.run([sys.executable, "-m", "py_compile", str(script)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            if result.returncode:
                findings.append(Finding("error", str(script.relative_to(ROOT)), f"Python syntax failed: {result.stderr.strip()}"))

    errors = [finding for finding in findings if finding.level == "error"]
    warnings = [finding for finding in findings if finding.level == "warning"]
    result = {
        "valid": not errors,
        "summary": {"skills": len(names), "errors": len(errors), "warnings": len(warnings)},
        "findings": [finding.__dict__ for finding in findings],
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for finding in findings:
            print(finding.line())
        print(f"\nSkills: {len(names)} | Errors: {len(errors)} | Warnings: {len(warnings)}")
        print("VALID" if not errors else "INVALID")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
