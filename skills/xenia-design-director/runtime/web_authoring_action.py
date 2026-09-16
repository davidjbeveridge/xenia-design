"""Runtime registration for bounded, source-hashed web scene authoring."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from .engine import Action, contained, file_hash
from .web_authoring import build_project, validate_web_spec

_FILES = ("index.html", "styles.css", "scene.json", "entry.mjs", "scene-player.mjs", "receipt.json")
_CHECK = "web-authoring-sources"


def _input(project: Path, stage: Mapping[str, Any], name: Any) -> Path:
    if not isinstance(name, str) or name not in stage["inputs"]:
        raise ValueError("web-author source must be a declared stage input")
    raw = project / name
    path = contained(project, name)
    if raw.is_symlink() or not path.is_file() or path.is_symlink():
        raise ValueError("web-author source must be a regular declared file")
    return path


def _output_dir(project: Path, stage: Mapping[str, Any], name: Any) -> tuple[str, tuple[str, ...]]:
    if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("web-author output_dir must be project-relative")
    base = Path(name).as_posix().rstrip("/")
    if not base or base == ".":
        raise ValueError("web-author output_dir must name a new subdirectory")
    expected = tuple(f"{base}/{item}" for item in _FILES)
    if tuple(stage["outputs"]) != expected:
        raise ValueError("web-author outputs must exactly match the generated project files")
    inputs = {contained(project, item) for item in stage["inputs"]}
    for output in expected:
        raw, path = project / output, contained(project, output)
        probe = raw
        while probe != project:
            if probe.is_symlink():
                raise ValueError("web-author output must not traverse a symlink")
            probe = probe.parent
        if path in inputs:
            raise ValueError("web-author output may not overlap an input")
        if path == project / ".visual-design" or project / ".visual-design" in path.parents:
            raise ValueError("runtime state paths are reserved")
    root = contained(project, base)
    if root in inputs:
        raise ValueError("web-author output directory may not overlap an input")
    if (project / base).is_symlink() or root.exists():
        raise ValueError("web-author output directory must be new; overwrite is forbidden")
    return base, expected


def _spec(project: Path, stage: Mapping[str, Any], name: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    path = _input(project, stage, name)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("web-author spec must be valid JSON") from exc
    if not isinstance(raw, dict):
        raise ValueError("web-author spec must be a JSON object")
    normalized = validate_web_spec(raw)
    expected_inputs = {name, *(source["path"] for source in normalized["sources"])}
    if set(stage["inputs"]) != expected_inputs:
        raise ValueError("web-author spec and every declared source must exactly match stage inputs")
    for source in normalized["sources"]:
        _input(project, stage, source["path"])
    return raw, normalized


def _declared_spec(project: Path, stage: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    matches = []
    for name in stage["inputs"]:
        if not name.endswith(".json"):
            continue
        try:
            matches.append(_spec(project, stage, name))
        except ValueError:
            continue
    if len(matches) != 1:
        raise ValueError("web-author stage must have exactly one declared web-author spec")
    return matches[0]


def _source_check(project: Path, path: Path, stage: dict) -> None:
    """This named check only revalidates declared source paths and hashes."""
    _, normalized = _declared_spec(project, stage)
    # build_project verifies the same hashes before writing. Keep this check narrow:
    # it deliberately makes no render, browser, accessibility, or quality claim.
    for source in normalized["sources"]:
        source_path = _input(project, stage, source["path"])
        if file_hash(source_path) != source["sha256"]:
            raise ValueError(f"web-author source hash mismatch: {source['path']}")


def web_author(project: Path, parameters: dict[str, Any], stage: dict[str, Any]) -> dict[str, Any]:
    project = project.resolve()
    if set(parameters) != {"spec", "output_dir"}:
        raise ValueError("web-author parameters must be exactly spec and output_dir")
    if set(stage.get("checks", [])) != {_CHECK}:
        raise ValueError("web-author requires only the web-authoring-sources check")
    raw, normalized = _spec(project, stage, parameters["spec"])
    output_dir, expected = _output_dir(project, stage, parameters["output_dir"])
    result = build_project(raw, output_dir, project_root=project)
    actual = tuple(result.get("files", ()))
    if actual != _FILES or Path(result.get("directory", "")).resolve() != contained(project, output_dir):
        raise ValueError("web-author build returned malformed generated file metadata")
    hashes = {name: file_hash(contained(project, name)) for name in expected}
    receipt = result.get("receipt")
    if not isinstance(receipt, Mapping) or set(receipt.get("files", {})) != set(_FILES) - {"receipt.json"}:
        raise ValueError("web-author build receipt is malformed")
    for name, digest in receipt["files"].items():
        if hashes[f"{output_dir}/{name}"] != digest:
            raise ValueError("web-author output hash does not match the build receipt")
    return {"trusted_action": "web-author", "outputs": hashes, "sources": normalized["sources"], "inspection": "uninspected"}


def register_web_authoring_action(runtime) -> None:
    root = Path(__file__).resolve().parent
    closure = (Path(__file__), root / "web_authoring.py", root / "scene.py", root / "assets" / "scene-player.mjs")
    runtime.register(Action("web-author", web_author, revision="web-author-v1", closure=closure,
                            provenance={"kind": "deterministic-web-authoring", "checks": [_CHECK]}))
    runtime.register_check(_CHECK, lambda path, stage: _source_check(runtime.project, path, stage))


__all__ = ["register_web_authoring_action", "web_author"]
