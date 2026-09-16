"""Bounded deterministic authoring for explanatory Xenia web scenes."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Mapping

from .scene import validate_scene

SCHEMA_VERSION = 1
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_SAFE_FAMILY = re.compile(r"^[A-Za-z0-9 _,'\"-]{1,80}$")
_MAX_SCENE_DIMENSION, _MAX_COORDINATE, _MAX_SCALE = 10_000, 100_000, 100
_MAX_STATES, _MAX_OBJECTS, _MAX_CLAIMS, _MAX_SOURCES = 24, 48, 48, 64


def _err(path: str, message: str) -> ValueError:
    return ValueError(f"{path}: {message}")


def _keys(value: Mapping[str, Any], allowed: set[str], path: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise _err(path, "has unknown field(s): " + ", ".join(unknown))


def _string(value: Any, path: str, *, maximum: int = 2_000) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _err(path, "must be a non-empty string")
    if len(value) > maximum:
        raise _err(path, f"must be at most {maximum} characters")
    return value


def _hash(value: Any, path: str) -> str:
    value = _string(value, path, maximum=64)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise _err(path, "must be a SHA-256 hex digest")
    return value.lower()


def _finite(value: Any, path: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise _err(path, "must be finite")
    if minimum is not None and value < minimum:
        raise _err(path, f"must be at least {minimum}")
    return float(value)


def _bounded(value: Any, path: str, *, minimum: float, maximum: float) -> float:
    numeric = _finite(value, path, minimum=minimum)
    if numeric > maximum:
        raise _err(path, f"must be at most {maximum}")
    return numeric


def _safe_path(value: Any, path: str) -> str:
    value = _string(value, path, maximum=512)
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise _err(path, "must be project-relative")
    return value


def canonical_hash(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _validate_scene_shape(scene: Any) -> None:
    if not isinstance(scene, Mapping):
        raise ValueError("scene must be an object")
    _keys(scene, {"width", "height", "states", "transitions"}, "scene")
    _bounded(scene.get("width"), "scene.width", minimum=1, maximum=_MAX_SCENE_DIMENSION)
    _bounded(scene.get("height"), "scene.height", minimum=1, maximum=_MAX_SCENE_DIMENSION)
    states = scene.get("states")
    if not isinstance(states, list) or not states or len(states) > _MAX_STATES:
        raise ValueError(f"scene.states must contain 1 to {_MAX_STATES} states")
    for si, state in enumerate(states):
        path = f"scene.states[{si}]"
        if not isinstance(state, Mapping):
            raise _err(path, "must be an object")
        _keys(state, {"id", "objects"}, path)
        _string(state.get("id"), f"{path}.id", maximum=80)
        objects = state.get("objects")
        if not isinstance(objects, list) or len(objects) > _MAX_OBJECTS:
            raise _err(f"{path}.objects", f"must contain at most {_MAX_OBJECTS} objects")
        for oi, obj in enumerate(objects):
            object_path = f"{path}.objects[{oi}]"
            if not isinstance(obj, Mapping):
                raise _err(object_path, "must be an object")
            _keys(obj, {"id", "anchor", "x", "y", "scale", "opacity", "claim_ids"}, object_path)
            _string(obj.get("id"), f"{object_path}.id", maximum=80)
            _string(obj.get("anchor"), f"{object_path}.anchor", maximum=240)
            _bounded(obj.get("x", 0), f"{object_path}.x", minimum=-_MAX_COORDINATE, maximum=_MAX_COORDINATE)
            _bounded(obj.get("y", 0), f"{object_path}.y", minimum=-_MAX_COORDINATE, maximum=_MAX_COORDINATE)
            _bounded(obj.get("scale", 1), f"{object_path}.scale", minimum=.001, maximum=_MAX_SCALE)
            _bounded(obj.get("opacity", 1), f"{object_path}.opacity", minimum=0, maximum=1)
            ids = obj.get("claim_ids", [])
            if not isinstance(ids, list) or len(ids) > _MAX_CLAIMS:
                raise _err(f"{object_path}.claim_ids", f"must contain at most {_MAX_CLAIMS} IDs")
            for ci, claim_id in enumerate(ids):
                _string(claim_id, f"{object_path}.claim_ids[{ci}]", maximum=80)
    transitions = scene.get("transitions", [])
    if not isinstance(transitions, list) or len(transitions) > _MAX_STATES * _MAX_STATES:
        raise ValueError("scene.transitions has too many entries")
    for i, transition in enumerate(transitions):
        path = f"scene.transitions[{i}]"
        if not isinstance(transition, Mapping):
            raise _err(path, "must be an object")
        _keys(transition, {"from", "to"}, path)
        _string(transition.get("from"), f"{path}.from", maximum=80)
        _string(transition.get("to"), f"{path}.to", maximum=80)


def validate_web_spec(data: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise ValueError("spec must be an object")
    _keys(data, {"schema_version", "identity", "content", "scene", "sources"}, "spec")
    required = {"schema_version", "identity", "content", "scene"}
    missing = sorted(required - set(data))
    if missing:
        raise ValueError("missing required field(s): " + ", ".join(missing))
    if type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise ValueError("schema_version must be integer 1")
    identity = data["identity"]
    if not isinstance(identity, Mapping):
        raise ValueError("identity must be an object")
    _keys(identity, {"name", "colors", "type"}, "identity")
    _string(identity.get("name"), "identity.name", maximum=160)
    colors = identity.get("colors")
    if not isinstance(colors, Mapping):
        raise ValueError("identity.colors must be an object")
    _keys(colors, {"foreground", "background"}, "identity.colors")
    for key in ("foreground", "background"):
        value = _string(colors.get(key), f"identity.colors.{key}")
        if not _HEX.fullmatch(value):
            raise _err(f"identity.colors.{key}", "must be #RRGGBB")
    typography = identity.get("type", {})
    if not isinstance(typography, Mapping):
        raise ValueError("identity.type must be an object")
    _keys(typography, {"family", "size"}, "identity.type")
    family = _string(typography.get("family", "system-ui"), "identity.type.family", maximum=80)
    if not _SAFE_FAMILY.fullmatch(family):
        raise _err("identity.type.family", "unsafe characters")
    _bounded(typography.get("size", 16), "identity.type.size", minimum=8, maximum=72)
    content = data["content"]
    if not isinstance(content, Mapping):
        raise ValueError("content must be an object")
    _keys(content, {"title", "intro", "synthetic_disclosure", "claims"}, "content")
    for key, maximum in (("title", 240), ("intro", 2_000), ("synthetic_disclosure", 1_000)):
        _string(content.get(key), f"content.{key}", maximum=maximum)
    claims = content.get("claims")
    if not isinstance(claims, list) or len(claims) > _MAX_CLAIMS:
        raise ValueError(f"content.claims must contain at most {_MAX_CLAIMS} claims")
    claim_ids: set[str] = set()
    for i, claim in enumerate(claims):
        path = f"content.claims[{i}]"
        if not isinstance(claim, Mapping):
            raise ValueError(f"{path} must be an object")
        _keys(claim, {"id", "text", "source"}, path)
        cid = _string(claim.get("id"), f"{path}.id", maximum=80)
        if cid in claim_ids:
            raise _err(f"{path}.id", "duplicate")
        claim_ids.add(cid)
        _string(claim.get("text"), f"{path}.text", maximum=2_000)
        _string(claim.get("source", "synthetic"), f"{path}.source", maximum=160)
    scene_input = data["scene"]
    _validate_scene_shape(scene_input)
    scene = validate_scene(scene_input)
    for state in scene_input["states"]:
        for obj in state["objects"]:
            refs = obj.get("claim_ids", [])
            if refs and any(ref not in claim_ids for ref in refs):
                raise ValueError(f"scene state {state['id']} object {obj['id']}: unknown claim reference")
    sources = data.get("sources", [])
    if not isinstance(sources, list) or len(sources) > _MAX_SOURCES:
        raise ValueError(f"sources must contain at most {_MAX_SOURCES} sources")
    normalized_sources, source_paths = [], set()
    for i, source in enumerate(sources):
        path = f"sources[{i}]"
        if not isinstance(source, Mapping):
            raise ValueError(f"{path} must be an object")
        _keys(source, {"path", "sha256"}, path)
        source_path = _safe_path(source.get("path"), f"{path}.path")
        if source_path in source_paths:
            raise _err(f"{path}.path", "duplicate")
        source_paths.add(source_path)
        normalized_sources.append({"path": source_path, "sha256": _hash(source.get("sha256"), f"{path}.sha256")})
    normalized_content = copy.deepcopy(dict(content))
    normalized_content["claims"] = [dict(claim, source=claim.get("source", "synthetic")) for claim in claims]
    return {"schema_version": 1, "identity": copy.deepcopy(dict(identity)), "content": normalized_content, "scene": scene, "sources": normalized_sources}


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def _html(spec: Mapping[str, Any]) -> str:
    title, intro = _escape(spec["content"]["title"]), _escape(spec["content"]["intro"])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><link rel="stylesheet" href="styles.css"></head><body><main id="app" data-title="{title}" data-intro="{intro}" data-disclosure="{_escape(spec["content"]["synthetic_disclosure"])}"><header><p class="eyebrow">Synthetic explanatory scene</p><h1 id="title"></h1><p id="intro"></p><p id="disclosure" class="disclosure"></p></header><nav aria-label="Scene controls"><button id="previous" type="button">Previous</button><button id="next" type="button">Next</button><button id="play" type="button">Play</button><button id="reduced" type="button" aria-pressed="false">Use reduced motion</button></nav><p id="state-label" aria-live="polite"></p><section id="stage" tabindex="0" aria-label="Explanatory scene"></section><section><h2>Claims</h2><ul id="claims"></ul></section></main><script type="module" src="entry.mjs"></script></body></html>'''


def _css_family(value: str) -> str:
    return "'" + value.replace("'", "\\'") + "'"


def _styles(spec: Mapping[str, Any]) -> str:
    c, t = spec["identity"]["colors"], spec["identity"].get("type", {})
    return f''':root{{--fg:{c["foreground"]};--bg:{c["background"]};--font:{_css_family(t.get("family", "system-ui"))};--size:{float(t.get("size", 16))}px}}*{{box-sizing:border-box}}html,body{{margin:0;min-height:100%;background:var(--bg);color:var(--fg);font-family:var(--font);font-size:var(--size)}}body{{line-height:1.55}}main{{max-width:72rem;margin:auto;padding:clamp(1rem,4vw,4rem)}}header{{max-width:52rem}}.eyebrow{{text-transform:uppercase;letter-spacing:.12em;font-size:.75rem}}.disclosure{{border-left:.2rem solid var(--fg);padding-left:.8rem}}nav{{display:flex;gap:.5rem;flex-wrap:wrap;margin:1.5rem 0}}button{{font:inherit;padding:.5rem .8rem;color:var(--fg);background:transparent;border:1px solid currentColor;border-radius:.25rem}}#stage{{min-height:24rem;position:relative;overflow:visible;border:1px solid currentColor;border-radius:.4rem;margin:1rem 0}}.scene-object{{position:absolute;left:0;top:0;display:block;width:max-content;min-width:6rem;max-width:calc(100% - 1rem);overflow-wrap:anywhere;padding:.5rem;border:1px solid currentColor;background:var(--bg);transform-origin:top left;will-change:transform,opacity}}#claims{{padding-left:1.2rem}}@media(prefers-reduced-motion:reduce){{.scene-object{{transition:none!important}}}}@media(max-width:420px){{main{{padding:.75rem}}#stage{{min-height:20rem}}}}'''


def _assert_no_symlink_components(root: Path, candidate: Path, *, label: str) -> None:
    """Reject symlinks below root while allowing macOS's /tmp -> /private/tmp alias."""
    cursor = candidate
    while True:
        if cursor.is_symlink():
            raise ValueError(f"{label} uses a symlink")
        if cursor.resolve(strict=False) == root:
            return
        parent = cursor.parent
        if parent == cursor:
            raise ValueError(f"{label} is outside project_root")
        cursor = parent


def _project_output_path(output_dir: str | os.PathLike[str], root: Path | None) -> Path:
    raw = Path(output_dir)
    if ".." in raw.parts:
        raise ValueError("output directory must not contain '..'")
    if root is None:
        return raw.absolute()
    candidate = root / raw if not raw.is_absolute() else raw
    try:
        relative = candidate.resolve(strict=False).relative_to(root)
    except ValueError as exc:
        raise ValueError("output directory must be inside project_root") from exc
    _assert_no_symlink_components(root, candidate, label="output directory")
    return root / relative


def build_project(spec: Mapping[str, Any], output_dir: str | os.PathLike[str], *, project_root: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    normalized = validate_web_spec(spec)
    root = Path(project_root).absolute() if project_root is not None else None
    if normalized["sources"] and root is None:
        raise ValueError("project_root is required when sources are declared")
    if root is not None:
        if root.is_symlink() or not root.is_dir():
            raise ValueError("project_root must be a real directory")
        root = root.resolve()
        for source in normalized["sources"]:
            source_path = root / source["path"]
            _assert_no_symlink_components(root, source_path, label=f"source path {source['path']}")
            if not source_path.is_file():
                raise ValueError(f"source does not exist: {source['path']}")
            if hashlib.sha256(source_path.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError(f"source hash mismatch: {source['path']}")
    target = _project_output_path(output_dir, root)
    player = Path(__file__).with_name("assets") / "scene-player.mjs"
    files = {"index.html": _html(normalized), "styles.css": _styles(normalized), "scene.json": _json(normalized["scene"]), "entry.mjs": _entry(normalized), "scene-player.mjs": player.read_text(encoding="utf-8")}
    receipt = {"schema_version": 1, "files": {name: hashlib.sha256(content.encode()).hexdigest() for name, content in files.items()}, "sources": normalized["sources"], "input_hash": canonical_hash(normalized)}
    files["receipt.json"] = _json(receipt)
    target.parent.mkdir(parents=True, exist_ok=True)
    if root is not None:
        _assert_no_symlink_components(root, target, label="output directory")
    try:
        os.mkdir(target)
    except FileExistsError as exc:
        raise ValueError("output directory must be fresh; existing directories are never replaced") from exc
    for name, content in files.items():
        with (target / name).open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    return {"directory": str(target), "files": list(files), "receipt": receipt}


def _entry(spec: Mapping[str, Any]) -> str:
    claim_data = json.dumps(spec["content"]["claims"], ensure_ascii=False, separators=(",", ":"))
    return '''import {ScenePlayer} from "./scene-player.mjs";
const claimData=__CLAIMS__,root=document.querySelector("#app"),stage=document.querySelector("#stage"),label=document.querySelector("#state-label"),reduced=document.querySelector("#reduced");const scene=await (await fetch("./scene.json")).json();document.querySelector("#title").textContent=root.dataset.title;document.querySelector("#intro").textContent=root.dataset.intro;document.querySelector("#disclosure").textContent=root.dataset.disclosure;const claims=document.querySelector("#claims");for(const claim of claimData){const li=document.createElement("li");li.dataset.claimId=claim.id;li.textContent=claim.text+" ("+claim.source+")";claims.append(li);}const objects={};for(const item of scene.states[0].objects){const el=document.createElement("div");el.className="scene-object";el.dataset.anchor=item.anchor;el.textContent=item.anchor;stage.append(el);objects[item.id]=el;}const clamp=(value,low,high)=>Math.max(low,Math.min(high,value));function render(state){const placed=[];let bottom=0;for(const item of state.objects){const el=objects[item.id];el.style.transform="none";el.style.opacity=String(item.opacity);const fit=Math.max(.001,(stage.clientWidth-16)/Math.max(1,el.offsetWidth)),scale=clamp(item.scale,.001,Math.min(100,fit)),width=el.offsetWidth*scale,height=el.offsetHeight*scale,available=Math.max(0,stage.clientWidth-width-16);let x=clamp((item.x/scene.width)*available,8,available+8),y=Math.max(8,(item.y/scene.height)*Math.max(0,stage.clientHeight-height-16));for(const prior of placed){if(x<prior.right&&x+width>prior.left&&y<prior.bottom&&y+height>prior.top)y=prior.bottom+8;}const box={left:x,right:x+width,top:y,bottom:y+height};placed.push(box);bottom=Math.max(bottom,box.bottom);el.style.transform=`translate(${x}px,${y}px) scale(${scale})`;}stage.style.minHeight=`${Math.max(320,bottom+16)}px`;label.textContent="State: "+state.state;}const player=new ScenePlayer(scene,stage,{dom:objects,reducedMotion:matchMedia("(prefers-reduced-motion: reduce)").matches,render});document.querySelector("#previous").onclick=()=>player.previous();document.querySelector("#next").onclick=()=>player.next();document.querySelector("#play").onclick=()=>player.autoplay();reduced.onclick=()=>{player.setReducedMotion(!player.reducedMotion);reduced.setAttribute("aria-pressed",String(player.reducedMotion));};window.addEventListener("resize",()=>player.render());window.addEventListener("beforeunload",()=>player.dispose());player.render();
'''.replace("__CLAIMS__", claim_data)


__all__ = ["validate_web_spec", "build_project", "canonical_hash"]
