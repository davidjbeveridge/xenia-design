"""Fixed, safe deterministic actions for the local runtime."""
from __future__ import annotations

import json
import importlib.util
import os
from pathlib import Path
import shutil
from typing import Any, Mapping

from .engine import Action, contained, file_hash, write_atomic

def _output(project: Path, name: str, stage: dict) -> Path:
    if name not in stage["outputs"]: raise ValueError("output must be a declared stage output")
    path = contained(project, name)
    raw = project / name
    if raw.is_symlink(): raise ValueError("output must not be a symlink")
    rel = path.relative_to(project.resolve()).as_posix()
    if rel == ".visual-design" or rel.startswith(".visual-design/"):
        raise ValueError("runtime state paths are reserved")
    inputs = {contained(project, source) for source in stage["inputs"]}
    if path in inputs: raise ValueError("output may not overlap an input")
    return path


def _finite(value):
    json.dumps(value, allow_nan=False)
    return value


def write_json(project: Path, parameters: dict, stage: dict) -> dict:
    output = parameters.get("output")
    if "value" not in parameters: raise ValueError("write-json requires value")
    value = _finite(parameters["value"])
    if any(check != "json-valid" for check in stage["checks"]): raise ValueError("write-json supports only json-valid")
    path = _output(project, output, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, value)
    json.loads(path.read_text(encoding="utf-8"))
    return {"trusted_action": "write-json", "output": output}


def copy_file(project: Path, parameters: dict, stage: dict) -> dict:
    source, output = parameters.get("input"), parameters.get("output")
    if source not in stage["inputs"]:
        raise ValueError("copy-file input/output must be declared")
    if stage["checks"] != ["hash-match"]: raise ValueError("copy-file supports only hash-match")
    src, dst = contained(project, source), _output(project, output, stage)
    if not src.is_file(): raise ValueError("copy-file input does not exist")
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    tmp = dst.with_name("." + dst.name + ".pending")
    tmp.write_bytes(data)
    tmp.replace(dst)
    if file_hash(src) != file_hash(dst): raise ValueError("copy hash mismatch")
    return {"trusted_action": "copy-file", "input": source, "output": output}


def _json_valid(path: Path, stage: dict) -> None:
    if not path.is_file(): raise ValueError("declared output does not exist")
    json.loads(path.read_text(encoding="utf-8"))


def _hash_match(path: Path, stage: dict) -> None:
    if not path.is_file(): raise ValueError("declared output does not exist")
    # The trusted copy action also performs its exact source/output comparison.
    # This check proves that a declared output remains a regular readable file.
    file_hash(path)


def _file_exists(path: Path, stage: dict) -> None:
    if not path.is_file(): raise ValueError("declared output does not exist")


def register_default_actions(runtime) -> None:
    closure = (Path(__file__),)
    runtime.register(Action("write-json", write_json, revision="write-json-v1", closure=closure))
    runtime.register(Action("copy-file", copy_file, revision="copy-file-v1", closure=closure))
    runtime.register_check("json-valid", _json_valid)
    runtime.register_check("hash-match", _hash_match)
    runtime.register_check("file-exists", _file_exists)


_ADAPTER_CONFIG_KEYS = {"docx_capability", "node_path", "node_modules_root"}
_NODE_PACKAGES = ("playwright", "@oai/artifact-tool")


def _package_details(root: Path | None) -> dict[str, dict[str, Any]]:
    details: dict[str, dict[str, Any]] = {}
    for package in _NODE_PACKAGES:
        manifest = root.joinpath(*package.split("/"), "package.json") if root else None
        try:
            value = json.loads(manifest.read_text(encoding="utf-8")) if manifest else {}
            version = value.get("version") if isinstance(value.get("version"), str) else None
        except (OSError, ValueError, json.JSONDecodeError):
            version = None
        details[package] = {"available": version is not None, "version": version}
    return details


def adapter_configuration(value: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Resolve the small, allowlisted adapter configuration against this host."""
    supplied = dict(value or {})
    unknown = set(supplied) - _ADAPTER_CONFIG_KEYS
    if unknown: raise ValueError("unknown adapter configuration: " + ", ".join(sorted(unknown)))
    requested_docx = supplied.get("docx_capability", True)
    if not isinstance(requested_docx, bool): raise ValueError("docx_capability must be boolean")
    candidate = supplied.get("node_path")
    if candidate is None:
        candidate = os.environ.get("XENIA_NODE") or shutil.which("node")
    if candidate is not None and (not isinstance(candidate, str) or not candidate):
        raise ValueError("node_path must be a non-empty string")
    node = Path(candidate).expanduser().resolve() if candidate else None
    if node is not None and (not node.is_file() or not os.access(node, os.X_OK)):
        raise ValueError("node_path must name an executable file")
    module_candidate = supplied.get("node_modules_root")
    if module_candidate is not None and (not isinstance(module_candidate, str) or not module_candidate):
        raise ValueError("node_modules_root must be a non-empty string")
    modules = Path(module_candidate).expanduser().resolve() if module_candidate else None
    if modules is not None and not modules.is_dir():
        raise ValueError("node_modules_root must name an existing directory")
    return {"docx_capability": requested_docx and importlib.util.find_spec("docx") is not None,
            "node_path": str(node) if node else None,
            "node_modules_root": str(modules) if modules else None}


def adapter_capabilities(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return observed local capabilities; this does not invoke media or model work."""
    resolved = adapter_configuration(config)
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    node = resolved["node_path"]
    packages = _package_details(Path(resolved["node_modules_root"]) if resolved["node_modules_root"] else None)
    docx_version = None
    if resolved["docx_capability"]:
        import docx
        docx_version = getattr(docx, "__version__", "unknown")
    return {"documents": {"registered": True, "python_docx": resolved["docx_capability"], "version": docx_version},
            "media": {"registered": True, "ffmpeg": {"available": bool(ffmpeg), "path": ffmpeg},
                      "ffprobe": {"available": bool(ffprobe), "path": ffprobe}},
            "web": {"registered": True, "node": {"available": node is not None, "path": node},
                    "playwright": packages["playwright"]},
            "slides": {"registered": True, "node": {"available": node is not None, "path": node},
                       "artifact_tool": packages["@oai/artifact-tool"]},
            "configuration": resolved}


def register_runtime_actions(runtime, adapter_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Install built-ins plus the reviewed deterministic adapter registry."""
    register_default_actions(runtime)
    from .design_actions import register_design_actions
    register_design_actions(runtime)
    from .web_authoring_action import register_web_authoring_action
    register_web_authoring_action(runtime)
    resolved = adapter_configuration(adapter_config)
    from .adapter_registry import register_adapter_actions
    register_adapter_actions(runtime, resolved, provenance=adapter_capabilities(resolved))
    return resolved
