"""Bounded adapter for the repository's deterministic Xenia web proof scripts.

This module deliberately owns transport and provenance only.  The inspect report
is recorded as measured evidence, but remains uninspected for visual quality.
"""
from __future__ import annotations

import contextlib
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.parse
from pathlib import Path
from typing import Iterable, Iterator, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]  # repository skills directory
REPO_ROOT = ROOT.parent
CAPTURE_SCRIPT = ROOT / "xenia-web-proof" / "scripts" / "capture.mjs"
INSPECT_SCRIPT = ROOT / "xenia-web-proof" / "scripts" / "inspect.mjs"
COMMON_SCRIPT = ROOT / "xenia-web-proof" / "scripts" / "common.mjs"
VIEWPORTS = (("320", 320, 900), ("390", 390, 900), ("768", 768, 900),
             ("1024", 1024, 900), ("1440", 1440, 900))


def _inside(root: Path, candidate: Path, label: str) -> Path:
    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if not resolved.is_relative_to(resolved_root):
        raise ValueError(f"{label} escapes project root")
    return resolved


def _entry(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value or os.path.isabs(value):
        raise ValueError("entry must be a non-empty project-relative path")
    path = _inside(root, root / value, "entry")
    if not path.is_file():
        raise FileNotFoundError(f"entry does not exist: {value}")
    return path


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        return


@contextlib.contextmanager
def serve_project(project_root: str | os.PathLike[str]) -> Iterator[str]:
    """Serve exactly project_root on loopback, using an ephemeral port."""
    root = Path(project_root).resolve()
    if not root.is_dir():
        raise ValueError("project_root must be an existing directory")
    handler = lambda *args, **kwargs: _QuietHandler(*args, directory=str(root), **kwargs)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _node(node_path: str | os.PathLike[str] | None) -> str:
    candidate = node_path or os.environ.get("XENIA_NODE") or shutil.which("node")
    if not candidate:
        raise FileNotFoundError("Node executable not found; set XENIA_NODE or provide node_path")
    path = Path(candidate).expanduser().resolve()
    if not path.is_file() or not os.access(path, os.X_OK):
        raise FileNotFoundError(f"Node executable is not runnable: {candidate}")
    return str(path)


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _viewport_arg(viewports: Sequence[tuple[str, int, int]]) -> str:
    return ",".join(f"{name}={width}x{height}" for name, width, height in viewports)


def _states(states: Sequence[Mapping[str, object]] | None) -> list[dict[str, object]]:
    """Validate the bounded, declarative interaction plan before subprocess use."""
    source: Sequence[Mapping[str, object]] = states if states is not None else ({"name": "base", "actions": []},)
    if not source or len(source) > 8:
        raise ValueError("states must contain from one to eight entries")
    names: set[str] = set()
    normalized: list[dict[str, object]] = []
    allowed_keys = {"Enter", "Escape", "Tab", "Space", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End", "PageUp", "PageDown"}
    for index, state in enumerate(source):
        if not isinstance(state, Mapping) or set(state) != {"name", "actions"}:
            raise ValueError(f"states[{index}] must contain only name and actions")
        name, actions = state["name"], state["actions"]
        if not isinstance(name, str) or not name or len(name) > 64 or not name.replace("_", "").replace("-", "").isalnum() or name in names:
            raise ValueError(f"states[{index}].name must be a unique safe name")
        names.add(name)
        if not isinstance(actions, Sequence) or isinstance(actions, (str, bytes)) or len(actions) > 16:
            raise ValueError(f"states[{index}].actions must contain at most 16 entries")
        approved: list[dict[str, object]] = []
        for action_index, action in enumerate(actions):
            if not isinstance(action, Mapping) or action.get("type") not in {"click", "press", "scroll"}:
                raise ValueError(f"states[{index}].actions[{action_index}] has an unsupported type")
            kind = action["type"]
            if kind == "scroll":
                if set(action) != {"type", "x", "y"} or not isinstance(action.get("x"), int) or not isinstance(action.get("y"), int) or abs(action["x"]) > 10000 or abs(action["y"]) > 10000:
                    raise ValueError(f"states[{index}].actions[{action_index}] scroll values must be bounded integers")
                approved.append({"type": "scroll", "x": action["x"], "y": action["y"]})
            elif kind == "click":
                selector = action.get("selector")
                if set(action) != {"type", "selector"} or not isinstance(selector, str) or not selector.strip() or len(selector) > 256:
                    raise ValueError(f"states[{index}].actions[{action_index}].selector must be a bounded CSS selector")
                approved.append({"type": "click", "selector": selector})
            else:
                selector, key = action.get("selector"), action.get("key")
                if set(action) != {"type", "selector", "key"} or not isinstance(selector, str) or not selector.strip() or len(selector) > 256 or key not in allowed_keys:
                    raise ValueError(f"states[{index}].actions[{action_index}] press is not allowed")
                approved.append({"type": "press", "selector": selector, "key": key})
        normalized.append({"name": name, "actions": approved})
    return normalized


def _node_modules_root(value: str | os.PathLike[str] | None, package: str) -> Path:
    if not value:
        raise FileNotFoundError(f"{package} is unavailable: configure node_modules_root")
    root = Path(value).expanduser().resolve()
    manifest = root.joinpath(*package.split("/"), "package.json")
    if not root.is_dir() or not manifest.is_file():
        raise FileNotFoundError(f"{package} is unavailable in configured node_modules_root")
    return root


def _node_environment(node_modules_root: Path) -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("NODE_PATH", None)
    environment["XENIA_NODE_MODULES_ROOT"] = str(node_modules_root)
    return environment


def _run(node: str, script: Path, args: list[str], *, node_modules_root: Path) -> None:
    completed = subprocess.run([node, str(script), *args], cwd=str(REPO_ROOT), text=True,
                               capture_output=True, check=False, timeout=120, env=_node_environment(node_modules_root))
    if completed.returncode:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"{script.name} failed ({completed.returncode}): {detail}")


def _evidence_normalize(report: Mapping[str, object]) -> dict[str, object]:
    from .evidence import normalize_web_inspection
    return normalize_web_inspection(report)


def capture_web_proof(
    project_root: str | os.PathLike[str],
    entry: str,
    output_dir: str | os.PathLike[str],
    *,
    dependency_files: Iterable[str],
    node_path: str | os.PathLike[str] | None = None,
    node_modules_root: str | os.PathLike[str] | None = None,
    viewports: Sequence[tuple[str, int, int]] = VIEWPORTS,
    themes: Sequence[str] = ("light", "dark"),
    reduced_motion: str = "reduce",
    states: Sequence[Mapping[str, object]] | None = None,
    requested_checks: Sequence[str] = ("overflow", "contrast", "fonts"),
) -> dict[str, object]:
    """Capture and inspect a fresh fixture, returning measured evidence."""
    root = Path(project_root).resolve()
    if not root.is_dir():
        raise ValueError("project_root must be an existing directory")
    entry_path = _entry(root, entry)
    output = Path(output_dir).expanduser().resolve()
    if output == root or output.is_relative_to(root):
        raise ValueError("output_dir must not be inside project root")
    if output.exists():
        if not output.is_dir() or any(output.iterdir()):
            raise FileExistsError("output_dir must be a fresh, empty staging destination")
    node = _node(node_path)
    modules = _node_modules_root(node_modules_root, "playwright")
    if not CAPTURE_SCRIPT.is_file() or not INSPECT_SCRIPT.is_file() or not COMMON_SCRIPT.is_file():
        raise FileNotFoundError("bundled xenia-web-proof scripts are missing")
    deps: dict[str, str] = {entry: _hash(entry_path)}
    for relative in dependency_files:
        if not isinstance(relative, str) or not relative or os.path.isabs(relative):
            raise ValueError("dependency_files must contain project-relative paths")
        path = _inside(root, root / relative, "dependency")
        if not path.is_file():
            raise FileNotFoundError(f"dependency does not exist: {relative}")
        deps[relative] = _hash(path)
    viewport_rows = tuple(viewports)
    if not viewport_rows:
        raise ValueError("viewports must not be empty")
    for name, width, height in viewport_rows:
        if not name or width < 100 or height < 100:
            raise ValueError("invalid viewport")
    if any(theme not in {"light", "dark"} for theme in themes):
        raise ValueError("themes must contain only light or dark")
    if reduced_motion not in {"reduce", "no-preference"}:
        raise ValueError("reduced_motion must be reduce or no-preference")
    state_plan = _states(states)
    state_json = json.dumps(state_plan, separators=(",", ":"), sort_keys=True)

    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.staging-", dir=str(output.parent)))
    try:
        with serve_project(root) as base_url:
            url = f"{base_url}/{urllib.parse.quote(entry_path.relative_to(root).as_posix())}"
            renders = staging / "renders"
            _run(node, CAPTURE_SCRIPT, ["--url", url, "--out", str(renders),
                                        "--viewports", _viewport_arg(viewport_rows),
                                        "--themes", ",".join(themes),
                                        "--reduced-motion", reduced_motion, "--states", state_json, "--full-page"], node_modules_root=modules)
            inspection_path = staging / "inspection.json"
            _run(node, INSPECT_SCRIPT, ["--url", url, "--out", str(inspection_path),
                                        "--viewports", _viewport_arg(viewport_rows),
                                        "--themes", ",".join(themes), "--reduced-motion", reduced_motion,
                                        "--states", state_json], node_modules_root=modules)
        report = json.loads(inspection_path.read_text(encoding="utf-8"))
        normalized = _evidence_normalize(report)
        captures = json.loads((renders / "manifest.json").read_text(encoding="utf-8"))
        if not isinstance(captures, Mapping) or not isinstance(captures.get("captures"), list):
            raise ValueError("capture manifest has no capture records")
        expected_matrix = {(state["name"], theme, name, reduced_motion) for state in state_plan for theme in themes for name, _, _ in viewport_rows}
        capture_matrix = {(row.get("state"), row.get("theme"), row.get("viewport", {}).get("name"), row.get("reduced_motion")) for row in captures.get("captures", []) if isinstance(row, Mapping) and isinstance(row.get("viewport"), Mapping)}
        inspection_matrix = {(row.get("state"), row.get("theme"), row.get("name"), row.get("reduced_motion")) for row in report.get("reports", []) if isinstance(row, Mapping)}
        if (capture_matrix != expected_matrix or inspection_matrix != expected_matrix or
                len(captures.get("captures", [])) != len(expected_matrix) or len(report.get("reports", [])) != len(expected_matrix)):
            raise ValueError("capture and inspection must each cover the declared state/theme/viewport/motion matrix")
        browser_versions = {
            value for value in (
                captures.get("runtime", {}).get("browser_version"),
                report.get("runtime", {}).get("browser_version"),
            ) if isinstance(value, str) and value
        }
        if len(browser_versions) != 1:
            raise ValueError("capture and inspection must report one matching browser version")
        node_version = subprocess.run([node, "--version"], text=True, capture_output=True, check=True, timeout=10).stdout.strip()
        manifest = {
            "schema_version": 1, "kind": "xenia-web-proof-adapter", "entry": entry,
            "dependencies": deps, "scripts": {"capture": _hash(CAPTURE_SCRIPT), "inspect": _hash(INSPECT_SCRIPT), "common": _hash(COMMON_SCRIPT)},
            "renderer": {"node": node_version, "browser": "chromium", "browser_version": browser_versions.pop(),
                         "playwright_version": _playwright_version(modules)},
            "viewports": [{"name": n, "width": w, "height": h} for n, w, h in viewport_rows],
            "themes": list(themes), "reduced_motion": reduced_motion, "states": state_plan, "inspection_status": "uninspected",
            "visual_quality": "uninspected", "measured": normalized,
            "requested_checks": list(requested_checks),
            "limitations": ["Centerpoint occlusion checks only visible interactive controls in each declared state.", "Runtime errors and failed assets are browser-observed transport signals; response bodies are not retained.", "Visual quality remains uninspected."],
        }
        (staging / "adapter-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        output.mkdir(parents=True, exist_ok=False)
        for item in staging.iterdir():
            shutil.move(str(item), str(output / item.name))
        staging.rmdir()
        return {"status": "blocked", "output_dir": str(output), "source": str(entry_path),
                "manifest": str(output / "adapter-manifest.json"), "inspection": str(output / "inspection.json"),
                "measured": normalized, "inspection_status": "uninspected",
                "blocked_reason": "visual quality inspection remains uninspected"}
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


run_web_proof = capture_web_proof


def _playwright_version(node_modules_root: Path) -> str | None:
    package = node_modules_root / "playwright" / "package.json"
    try:
        value = json.loads(package.read_text(encoding="utf-8"))
        return value.get("version")
    except (OSError, ValueError):
        return None
