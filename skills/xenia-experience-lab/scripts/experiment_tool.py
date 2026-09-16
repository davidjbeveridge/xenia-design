#!/usr/bin/env python3
"""Deterministic experiment packets and immutable evidence archives."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sys
import time
import math
from pathlib import Path, PurePosixPath
from typing import Any

MAX_COUNT = 1000
REQUIRED_STATE = (
    "render_seed", "source_seed", "parameters", "camera", "viewport", "time",
    "scroll", "input_trace", "interaction_state", "renderer", "protected_qualities",
)


class ToolError(ValueError):
    pass


def _json(value: str, label: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise ToolError(f"{label} must be valid JSON: {exc.msg}") from exc


def load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ToolError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ToolError("manifest must be a JSON object")
    return data


def sample(space: Any, count: int, seed: int | None) -> dict[str, Any]:
    if not isinstance(space, dict) or not space:
        raise ToolError("space must be a non-empty JSON object")
    if not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
        raise ToolError(f"count must be between 1 and {MAX_COUNT}")
    if seed is None:
        seed = int.from_bytes(os.urandom(8), "big")
    rng = random.Random(seed)
    dimensions: list[tuple[str, str, Any]] = []
    for name, spec in space.items():
        if not isinstance(name, str) or not name:
            raise ToolError("space parameter names must be non-empty strings")
        if isinstance(spec, list) and len(spec) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in spec):
            lo, hi = spec
            if not math.isfinite(float(lo)) or not math.isfinite(float(hi)) or lo > hi:
                raise ToolError(f"invalid numeric bounds for {name}")
            dimensions.append((name, "numeric", (lo, hi)))
            continue
        if isinstance(spec, list):
            choices = spec
        elif isinstance(spec, dict) and isinstance(spec.get("choices"), list):
            choices = spec["choices"]
        elif isinstance(spec, dict) and "min" in spec and "max" in spec:
            lo, hi = spec["min"], spec["max"]
            if isinstance(lo, bool) or isinstance(hi, bool) or not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)) or not math.isfinite(float(lo)) or not math.isfinite(float(hi)) or lo > hi:
                raise ToolError(f"invalid numeric bounds for {name}")
            dimensions.append((name, "numeric", (lo, hi)))
            continue
        else:
            raise ToolError(f"{name} must be [min,max] or a choices list")
        if not choices:
            raise ToolError(f"choices for {name} must not be empty")
        if any(isinstance(x, (dict, list)) or (isinstance(x, float) and not math.isfinite(x)) for x in choices):
            raise ToolError(f"choices for {name} must be scalar values")
        dimensions.append((name, "categorical", choices))
    packets = []
    seen: set[str] = set()
    for index in range(count):
        for _attempt in range(max(100, count * 20)):
            params = {}
            for name, kind, spec in dimensions:
                if kind == "numeric":
                    lo, hi = spec
                    params[name] = lo if lo == hi else lo + (hi - lo) * rng.random()
                else:
                    params[name] = spec[rng.randrange(len(spec))]
            tuple_key = json.dumps(params, sort_keys=True, separators=(",", ":"), allow_nan=False)
            if tuple_key not in seen:
                seen.add(tuple_key)
                break
        else:
            raise ToolError(f"cannot produce {count} unique parameter tuples within the bounded space")
        packet_id = f"exp-{index + 1:04d}-{hashlib.sha256(tuple_key.encode()).hexdigest()[:10]}"
        packets.append({"id": packet_id, "parameters": params})
    return {"seed": seed, "count": count, "space": space, "experiments": packets}


def _safe_relative(root: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ToolError(f"{label} entries must be non-empty relative paths")
    p = PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or "\\" in value:
        raise ToolError(f"unsafe {label} path: {value}")
    if root.is_symlink():
        raise ToolError(f"symlink root is not allowed: {root}")
    target = root
    for part in p.parts:
        target = target / part
        if target.is_symlink():
            raise ToolError(f"symlink is not allowed: {value}")
    try:
        target.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ToolError(f"unsafe {label} path: {value}") from exc
    if not target.is_file():
        raise ToolError(f"missing {label} file: {value}")
    return target


def _required(manifest: dict[str, Any]) -> None:
    missing = [key for key in REQUIRED_STATE if key not in manifest or manifest[key] in (None, "")]
    if missing:
        raise ToolError("manifest missing required reproducibility state: " + ", ".join(missing))
    renderer = manifest["renderer"]
    if not isinstance(renderer, dict) or not renderer.get("version"):
        raise ToolError("renderer must include captured version metadata")
    if not isinstance(manifest["protected_qualities"], list) or not manifest["protected_qualities"]:
        raise ToolError("protected_qualities must be a non-empty list")


def archive(project: Path, destination: Path, name: str, source_manifest: Path) -> dict[str, Any]:
    if not name or Path(name).name != name or name in {".", ".."}:
        raise ToolError("name must be a single safe directory name")
    probe = destination
    while not probe.exists() and probe != probe.parent:
        if probe.is_symlink():
            raise ToolError("archive destination cannot contain symlinks")
        probe = probe.parent
    if probe.is_symlink():
        raise ToolError("archive destination cannot contain symlinks")
    manifest = load_json(source_manifest)
    _required(manifest)
    target = destination / name
    if target.exists() or target.is_symlink():
        raise ToolError(f"archive already exists (immutable): {target}")
    files: list[dict[str, str]] = []
    entries = {"source": manifest.get("source", []), "assets": manifest.get("assets", []), "evidence": manifest.get("evidence", [])}
    for required in ("source", "evidence"):
        if not isinstance(entries[required], list) or not entries[required]:
            raise ToolError(f"{required} must be a non-empty explicit list of project-relative files")
    used_paths: set[str] = set()
    for category, listed in entries.items():
        if not isinstance(listed, list):
            raise ToolError(f"{category} must be an explicit list of project-relative files")
        for value in listed:
            src = _safe_relative(project, value, category)
            relative = PurePosixPath(category) / PurePosixPath(value)
            out = target / relative
            if relative.as_posix() in used_paths or out.exists() or out.is_symlink():
                raise ToolError(f"duplicate archive path: {relative}")
            used_paths.add(relative.as_posix())
            files.append({"path": relative.as_posix(), "source": str(value), "sha256": hashlib.sha256(src.read_bytes()).hexdigest()})
    target.mkdir(parents=True)
    try:
        for item in files:
            out = target / item["path"]
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project / item["source"], out)
        archived = dict(manifest)
        archived["archive_schema"] = 1
        archived["archived_at"] = time.time()
        archived["files"] = files
        (target / "manifest.json").write_text(json.dumps(archived, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return {"ok": True, "archive": str(target), "files": len(files), "manifest": str(target / "manifest.json")}


def verify(target: Path) -> dict[str, Any]:
    if target.is_symlink() or not target.is_dir():
        raise ToolError(f"archive is not a directory: {target}")
    manifest = load_json(target / "manifest.json")
    _required(manifest)
    errors = []
    if manifest.get("archive_schema") != 1:
        errors.append("archive_schema must be 1")
    entries = {category: manifest.get(category, []) for category in ("source", "assets", "evidence")}
    for required in ("source", "evidence"):
        if not isinstance(entries[required], list) or not entries[required]:
            errors.append(f"{required} must be a non-empty list")
    records = manifest.get("files")
    if not isinstance(records, list) or not records:
        errors.append("files must be a non-empty list")
        records = []
    seen_paths: set[str] = set()
    expected: dict[str, tuple[str, str]] = {}
    for category, values in entries.items():
        if isinstance(values, list):
            for value in values:
                if isinstance(value, str):
                    expected[f"{category}/{PurePosixPath(value).as_posix()}"] = (category, value)
    for item in records:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("sha256"), str):
            errors.append("malformed file record")
            continue
        if item["path"] in seen_paths:
            errors.append(f"duplicate file record: {item['path']}")
        seen_paths.add(item["path"])
        if item["path"] not in expected or item.get("source") != expected[item["path"]][1]:
            errors.append(f"file record does not correspond to explicit manifest list: {item['path']}")
        try:
            path = _safe_relative(target, item["path"], "archive")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != item["sha256"]:
                errors.append(f"hash mismatch: {item['path']}")
        except ToolError as exc:
            errors.append(str(exc))
    if set(expected) != seen_paths:
        errors.append("explicit source/assets/evidence lists and file records do not correspond exactly")
    return {"ok": not errors, "archive": str(target), "errors": errors, "review_required": True, "review_note": "Hashes prove preservation only; compare baseline/candidate with matching viewport, time, and inputs before claiming no regression."}


def compare(baseline: Path, candidate: Path) -> dict[str, Any]:
    """Check comparability without pretending metadata proves visual quality."""
    base_report, candidate_report = verify(baseline), verify(candidate)
    base, cand = load_json(baseline / "manifest.json"), load_json(candidate / "manifest.json")
    _required(base)
    _required(cand)
    fields = ("viewport", "time", "scroll", "input_trace", "interaction_state")
    mismatches = [field for field in fields if base.get(field) != cand.get(field)]
    for field in ("render_seed", "source_seed", "renderer"):
        if base.get(field) != cand.get(field):
            mismatches.append(field)
    missing_qualities = [quality for quality in base["protected_qualities"] if quality not in cand["protected_qualities"]]
    changed = {field: {"baseline": base.get(field), "candidate": cand.get(field)} for field in ("camera", "parameters") if base.get(field) != cand.get(field)}
    errors = list(base_report["errors"]) + list(candidate_report["errors"])
    return {
        "ok": not mismatches and not missing_qualities and not errors,
        "baseline": str(baseline),
        "candidate": str(candidate),
        "matching_context": not mismatches,
        "mismatches": mismatches,
        "missing_protected_qualities": missing_qualities,
        "allowed_experimental_changes": changed,
        "verification_errors": errors,
        "review_required": True,
        "no_regression_claim_allowed": False,
        "review_note": "A human must inspect the actual baseline and candidate outputs; metadata and hashes are not visual-quality proof.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--space", required=True, help="JSON object or @file.json")
    s.add_argument("--count", type=int, default=6)
    s.add_argument("--seed", type=int)
    a = sub.add_parser("archive")
    a.add_argument("--project", type=Path, required=True)
    a.add_argument("--archive", type=Path, required=True)
    a.add_argument("--name", required=True)
    a.add_argument("--manifest", type=Path, required=True)
    v = sub.add_parser("verify")
    v.add_argument("archive", type=Path)
    c = sub.add_parser("compare")
    c.add_argument("baseline", type=Path)
    c.add_argument("candidate", type=Path)
    try:
        args = parser.parse_args(argv)
        if args.command == "sample":
            raw = Path(args.space[1:]).read_text(encoding="utf-8") if args.space.startswith("@") else args.space
            seed = args.seed if args.seed is not None else int.from_bytes(os.urandom(8), "big")
            print(json.dumps(sample(_json(raw, "space"), args.count, seed), indent=2, sort_keys=True))
        elif args.command == "archive":
            print(json.dumps(archive(args.project, args.archive, args.name, args.manifest), indent=2, sort_keys=True))
        elif args.command == "verify":
            report = verify(args.archive)
            print(json.dumps(report, indent=2, sort_keys=True))
            return 0 if report["ok"] else 1
        else:
            report = compare(args.baseline, args.candidate)
            print(json.dumps(report, indent=2, sort_keys=True))
            return 0 if report["ok"] else 1
        return 0
    except (ToolError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
