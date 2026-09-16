#!/usr/bin/env python3
"""Read and atomically update provider preferences using only the standard library."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

MEDIA = ("image", "video", "music")


def user_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return Path(base).expanduser() / "xenia-design" / "providers.json" if base else Path.home() / ".config" / "xenia-design" / "providers.json"


def legacy_user_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return Path(base).expanduser() / "visual-design-skills" / "providers.json" if base else Path.home() / ".config" / "visual-design-skills" / "providers.json"


def preference_path() -> Path:
    """Use the new namespace when present, otherwise read the legacy file unchanged."""
    canonical = user_path()
    return canonical if canonical.exists() else legacy_user_path()


def environment_path() -> Path:
    """Resolve the namespaced environment record with a legacy read fallback."""
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    canonical = base / "xenia-design" / "environment.json"
    return canonical if canonical.exists() else base / "visual-design-skills" / "environment.json"


def project_path(project: str | None) -> Path:
    return (Path(project).expanduser() if project else Path.cwd()) / ".visual-design" / "providers.json"


def read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Invalid provider preferences at {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise SystemExit(f"Provider preferences must be a JSON object: {path}")
    return value


def providers(data: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    section = data.get("providers")
    if isinstance(section, dict):
        for medium in MEDIA:
            if isinstance(section.get(medium), str) and section[medium]:
                result[medium] = section[medium]
    # Accept the compact form too, so hand-authored preference files remain useful.
    for medium in MEDIA:
        if medium not in result and isinstance(data.get(medium), str) and data[medium]:
            result[medium] = data[medium]
    return result


def metadata(data: dict[str, Any]) -> dict[str, Any]:
    value = data.get("provider_meta", {})
    return value if isinstance(value, dict) else {}


def atomic_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    get = sub.add_parser("get", help="read one or all preferences")
    get.add_argument("medium", nargs="?", choices=MEDIA)
    get.add_argument("--all", action="store_true")
    get.add_argument("--scope", choices=("user", "project"), default="user")
    get.add_argument("--project")
    get.add_argument("--json", action="store_true")
    setp = sub.add_parser("set", help="atomically set one provider preference")
    setp.add_argument("medium", choices=MEDIA)
    setp.add_argument("provider")
    setp.add_argument("--scope", choices=("user", "project"), default="user")
    setp.add_argument("--project")
    setp.add_argument("--json", action="store_true")
    setp.add_argument("--alternative", action="append", default=[])
    setp.add_argument("--status", choices=("preferred", "unresolved", "unavailable"))
    setp.add_argument("--reason")
    resolve = sub.add_parser("resolve", help="merge project preferences over user preferences")
    resolve.add_argument("--project")
    resolve.add_argument("--json", action="store_true")
    return p


def output(value: Any, as_json: bool) -> None:
    print(json.dumps(value, indent=2, sort_keys=True) if as_json or isinstance(value, (dict, list)) else value)


def main() -> int:
    args = parser().parse_args()
    if args.command == "resolve":
        user = read(preference_path())
        project = read(project_path(args.project))
        merged = providers(user)
        merged.update(providers(project))
        merged_meta = {medium: value for medium, value in metadata(user).items() if medium in merged and medium not in providers(project) and isinstance(value, dict)}
        for medium, value in metadata(project).items():
            if medium in providers(project) and isinstance(value, dict):
                merged_meta[medium] = value
        decisions = {medium: {"provider": provider, "state": "blocked" if merged_meta.get(medium, {}).get("status") in ("unresolved", "unavailable") else "requires-verification"} for medium, provider in merged.items()}
        authorization = {"generation_authorized": False, "state": "requires-task-and-constraint-review", "reason": "Preference resolution never authorizes generation or spend. Review the current task, project contract, environment constraints and live capability first.", "constraint_sources": {"project": str(project_path(args.project).parent / "project.json"), "environment": str(environment_path())}}
        output({"providers": merged, "provider_meta": merged_meta, "decisions": decisions, "authorization": authorization, "sources": {"user": str(preference_path()), "project": str(project_path(args.project))}}, args.json)
        return 0
    path = user_path() if args.scope == "user" else project_path(args.project)
    # A first write in the new namespace migrates the in-memory legacy record
    # without modifying the legacy file. Preserve unknown fields and metadata.
    source = preference_path() if args.scope == "user" else path
    data = read(source)
    if args.command == "get":
        if args.medium and not args.all:
            output(providers(data).get(args.medium), args.json)
        else:
            output(data, args.json)
        return 0
    if not args.provider.strip():
        raise SystemExit("Provider identifier must be non-empty")
    data.setdefault("providers", {})
    if not isinstance(data["providers"], dict):
        raise SystemExit(f"The providers field must be an object: {path}")
    previous = providers(data).get(args.medium)
    data["providers"][args.medium] = args.provider
    meta = data.get("provider_meta")
    if isinstance(meta, dict) and previous != args.provider:
        meta.pop(args.medium, None)
    if args.alternative or args.reason or args.status is not None:
        meta = data.setdefault("provider_meta", {})
        if not isinstance(meta, dict):
            raise SystemExit(f"The provider_meta field must be an object: {path}")
        entry = meta.setdefault(args.medium, {})
        if not isinstance(entry, dict):
            entry = {}
            meta[args.medium] = entry
        if args.status == "preferred":
            entry.pop("reason", None)
        if args.status is not None:
            entry["status"] = args.status
        else:
            entry.setdefault("status", "preferred")
        if args.alternative:
            entry["alternatives"] = list(dict.fromkeys(args.alternative))
        if args.reason:
            entry["reason"] = args.reason
    atomic_write(path, data)
    output({"path": str(path), "medium": args.medium, "provider": args.provider}, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
