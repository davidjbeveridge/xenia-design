#!/usr/bin/env python3
"""Install the Xenia Design suite into Codex or Claude Code skill paths."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parent
SKILLS_ROOT = ROOT / "skills"
MANIFEST_PATH = ROOT / "manifest.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        required=True,
        choices=("codex-user", "claude-user", "both-user", "codex-repo", "claude-repo", "both-repo"),
    )
    parser.add_argument("--repo", type=Path, help="Repository root for *-repo targets; defaults to the current directory")
    parser.add_argument("--skills", help="Comma-separated skill names; defaults to the complete suite")
    parser.add_argument("--link", action="store_true", help="Create directory symlinks instead of copying")
    parser.add_argument("--force", action="store_true", help="Replace an existing skill destination")
    parser.add_argument("--no-dependencies", action="store_true", help="Do not expand manifest dependencies")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def load_manifest() -> dict:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not load manifest: {exc}") from exc
    if not isinstance(data.get("skills"), list):
        raise SystemExit("Manifest has no skills array")
    return data


def skill_names(manifest: dict) -> list[str]:
    names = []
    for entry in manifest["skills"]:
        name = entry if isinstance(entry, str) else entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name:
            raise SystemExit(f"Invalid skill entry in manifest: {entry!r}")
        names.append(name)
    return names


def expand_dependencies(selected: list[str], manifest: dict) -> list[str]:
    dependencies = manifest.get("dependencies", {})
    ordered = []
    seen = set()

    def visit(name: str) -> None:
        if name in seen:
            return
        seen.add(name)
        for dependency in dependencies.get(name, []):
            visit(str(dependency))
        ordered.append(name)

    for name in selected:
        visit(name)
    canonical = skill_names(manifest)
    return [name for name in canonical if name in ordered] + [name for name in ordered if name not in canonical]


def destinations(target: str, repo: Path | None) -> list[Path]:
    home = Path.home()
    project = (repo or Path.cwd()).resolve()
    mapping = {
        "codex-user": [home / ".codex" / "skills"],
        "claude-user": [home / ".claude" / "skills"],
        "both-user": [home / ".codex" / "skills", home / ".claude" / "skills"],
        "codex-repo": [project / ".agents" / "skills"],
        "claude-repo": [project / ".claude" / "skills"],
        "both-repo": [project / ".agents" / "skills", project / ".claude" / "skills"],
    }
    return mapping[target]


def remove_existing(path: Path, dry_run: bool) -> None:
    if dry_run:
        return
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def install_one(source: Path, destination: Path, *, link: bool, force: bool, dry_run: bool) -> str:
    if destination.exists() or destination.is_symlink():
        if not force:
            return f"SKIP  {destination} (exists; use --force)"
        remove_existing(destination, dry_run)
    action = "LINK" if link else "COPY"
    if not dry_run:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if link:
            destination.symlink_to(source, target_is_directory=True)
        else:
            shutil.copytree(source, destination, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    return f"{action}  {source.name} -> {destination}"


def main() -> int:
    args = parse_args()
    manifest = load_manifest()
    available = skill_names(manifest)
    available_set = set(available)
    selected = available
    if args.skills:
        selected = [item.strip() for item in args.skills.split(",") if item.strip()]
        unknown = sorted(set(selected) - available_set)
        if unknown:
            print(f"Unknown skills: {', '.join(unknown)}", file=sys.stderr)
            return 2
        # De-duplicate while preserving request order.
        selected = list(dict.fromkeys(selected))
    if not args.no_dependencies:
        selected = expand_dependencies(selected, manifest)
    unknown_dependencies = sorted(set(selected) - available_set)
    if unknown_dependencies:
        print(f"Manifest references unknown dependencies: {', '.join(unknown_dependencies)}", file=sys.stderr)
        return 2

    output = []
    skipped = 0
    for base in destinations(args.target, args.repo):
        for name in selected:
            source = SKILLS_ROOT / name
            if not (source / "SKILL.md").is_file():
                print(f"Missing source skill: {source}", file=sys.stderr)
                return 2
            message = install_one(source, base / name, link=args.link, force=args.force, dry_run=args.dry_run)
            output.append(message)
            if message.startswith("SKIP"):
                skipped += 1

    if args.dry_run:
        print("DRY RUN")
    print("\n".join(output))
    installed = len(output) - skipped
    print(f"\nInstalled/planned: {installed}; skipped: {skipped}; skills selected: {len(selected)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
