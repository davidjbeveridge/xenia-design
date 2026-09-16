#!/usr/bin/env python3
"""Inspect, bootstrap, and check visual design project setup (stdlib only)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Any

PURPOSES = ("artifact", "campaign", "system", "extension")
GENERATED = (Path(".visual-design/project.json"), Path("DESIGN_PROJECT.md"))
MANIFESTS = ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", "composer.json", "Gemfile", "Makefile")
ENTRYPOINTS = ("index.html", "src", "app", "main.py", "main.js", "main.ts", "README.md")
EXECUTABLES = ("node", "npm", "python3", "uv", "cargo", "ffmpeg", "convert", "git")


def project_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    if not path.exists() or not path.is_dir():
        raise ValueError(f"project must be an existing directory: {path}")
    return path.resolve()


def inside(project: Path, relative: Path) -> Path:
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"reference must be project-relative and cannot contain '..': {relative}")
    target = project / relative
    current = project
    for part in relative.parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"refusing symlink ancestor: {current}")
    if target.is_symlink():
        raise ValueError(f"refusing symlink target: {target}")
    resolved_parent = target.parent.resolve(strict=False)
    try:
        resolved_parent.relative_to(project)
    except ValueError as exc:
        raise ValueError(f"target escapes project: {target}") from exc
    return target


def read_json(path: Path) -> tuple[Any | None, str | None]:
    try:
        if path.stat().st_size > 1_048_576:
            return None, "file exceeds 1 MiB safety limit"
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, str(exc)


def inspect(project: Path) -> dict[str, Any]:
    manifests = [name for name in MANIFESTS if (project / name).is_file()]
    entrypoints = [name for name in ENTRYPOINTS if (project / name).exists()]
    preferences: list[str] = []
    for candidate in (Path(".visual-design/providers.json"), Path(".visual-design/project.json")):
        path = project / candidate
        if path.is_file():
            preferences.append(str(candidate))
    system = project / "VISUAL_DESIGN_SYSTEM.md"
    return {
        "project": str(project),
        "manifests": manifests,
        "entrypoints": entrypoints,
        "preferences": preferences,
        "canonical_system": {"path": str(system), "present": system.is_file()},
        "executables": {name: shutil.which(name) is not None for name in EXECUTABLES},
    }


def scaffold(name: str, purpose: str, canonical_system: str | None) -> tuple[dict[str, Any], str]:
    profile = {
        "name": name,
        "purpose": purpose,
        "modalities": [],
        "ambition": {"value": None, "status": "open"},
        "identity_approach": {"value": None, "status": "open"},
        "approval": {"value": None, "status": "open"},
        "editable_formats": [],
        "provider_override_link": None,
        "gates": {
            "privacy": {"status": "unapproved", "value": None},
            "spend": {"status": "unapproved", "value": None},
            "publication": {"status": "unapproved", "value": None},
        },
    }
    data = {
        "schema_version": 1,
        "project": profile,
        "decisions": {"confirmed": [], "deferred": [], "open": ["modalities", "ambition", "identity_approach", "approval", "editable_formats", "provider_override_link"]},
        "constraints": [],
        "canonical_system": canonical_system,
        "status": {"installed": "unknown", "authenticated": "unknown", "tested": "unknown"},
        "readiness": {"rendered": "not_tested", "live": "not_tested", "first_artifact_smoke_test": "requires_auth_and_cost_approval"},
    }
    system_note = f"Adopted canonical system: `{canonical_system}`." if canonical_system else "Canonical system: none detected; do not invent one."
    markdown = (
        f"# Design project: {name}\n\n"
        f"Purpose: `{purpose}`\n\n"
        "Canonical decision record: `.visual-design/project.json`.\n\n"
        f"{system_note}\n\n"
        "This is a setup scaffold; do not infer confirmed identity, approvals, or readiness. "
        "Use the visual design director to create or extend the project after decisions are confirmed. "
        "Run the setup check command before dispatching work. Setup does not prove rendered or live readiness.\n"
    )
    return data, markdown


def init(project: Path, name: str, purpose: str, canonical_system: str | None = None) -> dict[str, Any]:
    targets = [inside(project, relative) for relative in GENERATED]
    present = [target.exists() for target in targets]
    if any(target.exists() and not target.is_file() for target in targets):
        raise ValueError("setup target exists but is not a regular file")
    if all(present):
        return {"project": str(project), "status": "already_present", "files": [str(p.relative_to(project)) for p in targets], "changed": False}
    if any(present):
        raise ValueError("partial setup exists; refusing to overwrite or create a partial scaffold")
    # Preflight all paths before making either directory or file.
    if not name.strip():
        raise ValueError("name must be non-empty")
    if canonical_system is not None:
        canonical_path = inside(project, Path(canonical_system))
        if not canonical_path.is_file():
            raise ValueError(f"canonical system must be an existing file: {canonical_system}")
        canonical_value = canonical_system
    else:
        canonical_value = "VISUAL_DESIGN_SYSTEM.md" if (project / "VISUAL_DESIGN_SYSTEM.md").is_file() else None
    data, markdown = scaffold(name.strip(), purpose, canonical_value)
    targets[0].parent.mkdir(parents=True, exist_ok=True)
    created: list[tuple[Path, int]] = []
    try:
        for target, content in ((targets[0], json.dumps(data, indent=2, sort_keys=True) + "\n"), (targets[1], markdown)):
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            created.append((target, os.fstat(descriptor).st_ino))
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
            except Exception:
                # fdopen owns the descriptor after this point.
                raise
    except Exception:
        # Remove only files successfully created by this invocation.
        for target, inode in created:
            try:
                if target.is_file() and not target.is_symlink() and target.stat().st_ino == inode:
                    target.unlink()
            except OSError:
                pass
        raise
    return {"project": str(project), "status": "created", "files": [str(p.relative_to(project)) for p in targets], "changed": True}


def check(project: Path) -> dict[str, Any]:
    result: dict[str, Any] = {"project": str(project), "errors": [], "warnings": [], "setup": {}, "readiness": {"rendered": "not_tested", "live": "not_tested"}}
    try:
        config = inside(project, GENERATED[0])
        doc = inside(project, GENERATED[1])
    except ValueError as exc:
        result["setup"] = {"project_json": False, "design_project": False, "canonical_system": False, "status": "needs-decisions"}
        result["errors"].append(str(exc))
        result["ok"] = False
        return result
    result["setup"] = {"project_json": config.is_file(), "design_project": doc.is_file(), "canonical_system": (project / "VISUAL_DESIGN_SYSTEM.md").is_file(), "pending_decisions": []}
    if not config.exists(): result["errors"].append(".visual-design/project.json is missing")
    if not doc.exists(): result["errors"].append("DESIGN_PROJECT.md is missing")
    if config.is_symlink(): result["errors"].append(".visual-design/project.json must not be a symlink")
    elif config.exists() and not config.is_file(): result["errors"].append(".visual-design/project.json is not a file")
    elif config.is_file():
        data, error = read_json(config)
        if error or not isinstance(data, dict): result["errors"].append(".visual-design/project.json is invalid JSON object" if error else "project.json must be an object")
        else:
            if data.get("schema_version") != 1: result["errors"].append("unsupported or missing schema_version")
            if not isinstance(data.get("project"), dict): result["errors"].append("project profile is missing")
            canonical = data.get("canonical_system")
            if canonical:
                try:
                    ref = inside(project, Path(str(canonical)))
                    if not ref.is_file():
                        result["errors"].append(f"broken canonical_system reference: {canonical}")
                    else:
                        result["setup"]["canonical_system"] = True
                except ValueError: result["errors"].append(f"canonical_system reference escapes project: {canonical}")
            provider_link = data.get("project", {}).get("provider_override_link") if isinstance(data.get("project"), dict) else None
            if provider_link:
                if not isinstance(provider_link, str):
                    result["errors"].append("provider_override_link must be a project-relative string")
                else:
                    try:
                        ref = inside(project, Path(provider_link))
                        if not ref.is_file(): result["errors"].append(f"broken provider_override_link reference: {provider_link}")
                    except ValueError: result["errors"].append(f"provider_override_link escapes project: {provider_link}")
            status = data.get("status", {})
            if not isinstance(status, dict) or not all(key in status for key in ("installed", "authenticated", "tested")):
                result["warnings"].append("independent installed/authenticated/tested status is incomplete")
            decisions = data.get("decisions", {})
            pending = []
            if isinstance(decisions, dict):
                for state in ("open", "deferred"):
                    values = decisions.get(state, [])
                    if isinstance(values, list):
                        pending.extend(str(item) for item in values)
            result["setup"]["pending_decisions"] = pending
    if doc.is_symlink(): result["errors"].append("DESIGN_PROJECT.md must not be a symlink")
    elif doc.exists() and not doc.is_file(): result["errors"].append("DESIGN_PROJECT.md is not a file")
    if not result["setup"]["canonical_system"]: result["warnings"].append("VISUAL_DESIGN_SYSTEM.md not found; no canonical system adopted")
    result["setup"]["status"] = "needs-decisions" if result["setup"].get("pending_decisions") else "draft"
    result["ok"] = not result["errors"]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("inspect", "check"):
        sub.add_parser(command).add_argument("project")
    init_parser = sub.add_parser("init")
    init_parser.add_argument("project")
    init_parser.add_argument("--name", required=True)
    init_parser.add_argument("--purpose", choices=PURPOSES, required=True)
    init_parser.add_argument("--canonical-system")
    args = parser.parse_args()
    try:
        project = project_path(args.project)
        value = inspect(project) if args.command == "inspect" else check(project) if args.command == "check" else init(project, args.name, args.purpose, args.canonical_system)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(value, indent=2, sort_keys=True))
    return 1 if args.command == "check" and not value["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
