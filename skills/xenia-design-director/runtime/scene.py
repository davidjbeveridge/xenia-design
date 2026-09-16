"""Declarative scene validation and deterministic state interpolation."""
from __future__ import annotations
import math
from typing import Any, Mapping

class SceneError(ValueError): pass

def _num(value: Any, name: str, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (positive and value <= 0):
        raise SceneError(f"{name} must be finite" + (" and positive" if positive else ""))
    return float(value)

def validate_scene(scene: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(scene, Mapping): raise SceneError("scene must be an object")
    width, height = _num(scene.get("width"), "width", True), _num(scene.get("height"), "height", True)
    states = scene.get("states")
    if not isinstance(states, list) or not states: raise SceneError("scene needs finite states")
    seen_states: set[str] = set(); normalized = []
    baseline: set[str] | None = None; anchors: dict[str, str] = {}
    for state in states:
        sid = state.get("id") if isinstance(state, Mapping) else None
        if not isinstance(sid, str) or not sid or sid in seen_states: raise SceneError("state ids must be unique nonempty strings")
        seen_states.add(sid); objects = state.get("objects")
        if not isinstance(objects, list): raise SceneError(f"state {sid} needs objects")
        ids: set[str] = set(); out = []
        for obj in objects:
            if not isinstance(obj, Mapping) or not isinstance(obj.get("id"), str) or not obj["id"] or obj["id"] in ids: raise SceneError(f"state {sid} has duplicate or invalid object id")
            if not isinstance(obj.get("anchor"), str) or not obj["anchor"]: raise SceneError(f"object {obj['id']} needs semantic anchor")
            opacity = _num(obj.get("opacity", 1), "opacity")
            if not 0 <= opacity <= 1: raise SceneError("opacity must be between 0 and 1")
            if obj["id"] in anchors and anchors[obj["id"]] != obj["anchor"]: raise SceneError(f"object {obj['id']} changes semantic anchor")
            anchors[obj["id"]] = obj["anchor"]
            ids.add(obj["id"]); out.append({"id": obj["id"], "anchor": obj["anchor"], "x": _num(obj.get("x", 0), "x"), "y": _num(obj.get("y", 0), "y"), "scale": _num(obj.get("scale", 1), "scale", True), "opacity": opacity})
        if baseline is None: baseline = ids
        elif ids != baseline: raise SceneError(f"state {sid} breaks persistent object correspondence; missing IDs: {sorted(baseline - ids)}; extra IDs: {sorted(ids - baseline)}")
        normalized.append({"id": sid, "objects": out})
    transitions = scene.get("transitions", [])
    if not isinstance(transitions, list): raise SceneError("transitions must be an array")
    valid = {(item.get("from"), item.get("to")) for item in transitions if isinstance(item, Mapping)}
    if any(not isinstance(item, Mapping) or item.get("from") not in seen_states or item.get("to") not in seen_states for item in transitions): raise SceneError("transition references unknown state")
    return {"width": width, "height": height, "states": normalized, "transitions": list(transitions)}

def viewport_fit(scene_width: float, scene_height: float, viewport_width: float, viewport_height: float) -> dict[str, float]:
    sw, sh = _num(scene_width, "scene_width", True), _num(scene_height, "scene_height", True)
    vw, vh = _num(viewport_width, "viewport_width", True), _num(viewport_height, "viewport_height", True)
    scale = min(vw / sw, vh / sh)
    return {"scale": scale, "x": (vw - sw * scale) / 2, "y": (vh - sh * scale) / 2, "width": sw * scale, "height": sh * scale}

def seek_scene(scene: Mapping[str, Any], progress: float, *, reduced_motion: bool = False) -> dict[str, Any]:
    spec = validate_scene(scene); p = _num(progress, "progress")
    if not 0 <= p <= 1: raise SceneError("progress must be between 0 and 1")
    states = spec["states"]
    if reduced_motion:
        index = min(len(states) - 1, max(0, int(round(p * (len(states) - 1)))))
        return {"state": states[index]["id"], "progress": p, "objects": states[index]["objects"]}
    pos = p * (len(states) - 1); left = min(int(pos), len(states) - 1); right = min(left + 1, len(states) - 1); t = pos - left
    by_left = {x["id"]: x for x in states[left]["objects"]}; by_right = {x["id"]: x for x in states[right]["objects"]}
    objects = []
    for oid in sorted(by_left):
        a, b = by_left[oid], by_right[oid]
        objects.append({"id": oid, "anchor": a["anchor"], **{key: a[key] + (b[key] - a[key]) * t for key in ("x", "y", "scale")}, "opacity": max(0.0, min(1.0, a["opacity"] + (b["opacity"] - a["opacity"]) * t))})
    return {"state": states[left]["id"] if t < .5 else states[right]["id"], "progress": p, "objects": objects}
