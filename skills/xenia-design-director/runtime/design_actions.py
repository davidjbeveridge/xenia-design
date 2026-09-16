"""Bounded deterministic actions for project data and treatment search."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from .engine import Action, contained, file_hash, write_atomic
from . import creative
from . import projections
from . import search


def _input(project: Path, stage: Mapping[str, Any], name: Any) -> Path:
    if not isinstance(name, str) or name not in stage["inputs"]:
        raise ValueError("design source must be a declared stage input")
    path = contained(project, name)
    if not path.is_file() or path.is_symlink():
        raise ValueError("design source must be a regular declared file")
    return path


def _output(project: Path, stage: Mapping[str, Any], name: Any) -> Path:
    if not isinstance(name, str) or list(stage["outputs"]) != [name]:
        raise ValueError("design action requires exactly one declared output")
    path = contained(project, name)
    raw = project / name
    if raw.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("design output must be a regular file")
    if path == project / ".visual-design" or (project / ".visual-design") in path.parents:
        raise ValueError("runtime state paths are reserved")
    if path in {contained(project, x) for x in stage["inputs"]}:
        raise ValueError("output may not overlap an input")
    return path


def _spec(project: Path, stage: Mapping[str, Any], name: Any) -> dict[str, Any]:
    path = _input(project, stage, name)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("design spec must be valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("design spec must be a JSON object")
    source_files = value.get("source_files", [])
    if not isinstance(source_files, list) or any(not isinstance(item, str) for item in source_files):
        raise ValueError("source_files must be a list of paths")
    if set(source_files) - set(stage["inputs"]):
        raise ValueError("every spec source file must be a declared stage input")
    for item in source_files:
        _input(project, stage, item)
    return value


def _write(project: Path, stage: Mapping[str, Any], name: str, value: Mapping[str, Any]) -> dict[str, Any]:
    output = _output(project, stage, name)
    try:
        encoded = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    except (TypeError, ValueError) as exc:
        raise ValueError("design output must be finite JSON") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(output, json.loads(encoded))
    json.loads(output.read_text(encoding="utf-8"))
    return {"trusted_action": stage["action"], "output": name, "output_hash": file_hash(output), "inspection": "uninspected"}


def project_data(project: Path, parameters: dict[str, Any], stage: dict[str, Any]) -> dict[str, Any]:
    if set(parameters) != {"spec", "output"}:
        raise ValueError("project-data parameters must be exactly spec and output")
    spec = _spec(project, stage, parameters["spec"])
    required = {"canonical", "topology", "theme", "scenario"}
    if not required <= set(spec):
        raise ValueError("project-data spec requires canonical, topology, theme, and scenario")
    result = projections.build_projection(spec["canonical"], spec["topology"], spec["theme"], spec["scenario"], production=spec.get("production", False))
    receipt = _write(project, {**stage, "action": "project-data"}, parameters["output"], result)
    receipt["hashes"] = {key: result[key] for key in ("canonical_data_hash", "topology_hash", "theme_hash", "scenario_hash")}
    return receipt


def search_treatments(project: Path, parameters: dict[str, Any], stage: dict[str, Any]) -> dict[str, Any]:
    if set(parameters) != {"spec", "output"}:
        raise ValueError("search-treatments parameters must be exactly spec and output")
    spec = _spec(project, stage, parameters["spec"])
    for key in ("axes", "seed", "media"):
        if key not in spec:
            raise ValueError(f"search-treatments spec requires {key}")
    result = creative.creative_search(spec["axes"], seed=spec["seed"], media=spec["media"], count=spec.get("count", 64), protected=spec.get("protected", []))
    if "query" in spec:
        corpus = spec.get("corpus")
        if corpus is not None:
            _input(project, stage, corpus)
        refs = creative.retrieve_mechanisms(spec["query"], medium=spec["media"], limit=spec.get("reference_limit", 6), corpus_path=contained(project, corpus) if corpus else None)
        result["mechanism_references"] = refs
    receipt = _write(project, {**stage, "action": "search-treatments"}, parameters["output"], result)
    receipt["hashes"] = {"output_hash": receipt["output_hash"]}
    return receipt


def register_design_actions(runtime) -> None:
    root = Path(__file__).resolve().parent
    closure = (Path(__file__), root / "projections.py", root / "search.py", root / "creative.py", root / "assets" / "mechanisms.json")
    provenance = {"kind": "deterministic-design-actions", "modules": [path.name for path in closure]}
    runtime.register(Action("project-data", project_data, revision="project-data-v1", closure=closure, provenance=provenance))
    runtime.register(Action("search-treatments", search_treatments, revision="search-treatments-v1", closure=closure, provenance=provenance))
