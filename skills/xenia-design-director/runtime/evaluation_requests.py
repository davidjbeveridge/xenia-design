"""Evaluation-only, hash-bound host dispatch preparation.

This module prepares a future benchmark runner's request.  It never calls a
model, invokes normal runtime routing, or treats an observed output as quality
proof.  Frontier identities are permitted only because a separately approved
evaluation row binds the exact route, task fixture, seed, and qualification.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any, Mapping

from .evaluation import EvaluationError, expand_matrix
from .packets import packet_hash


class EvaluationRequestError(ValueError):
    pass


_HASH = set("0123456789abcdef")
_FRONTIER = {"gpt-5.6-sol", "gpt-6-astra"}
_ROUTES = {"baseline_frontier", "new_frontier_ablation"}
_BOUNDARIES = {"max_active_seconds": 1200, "max_repair_cycles": 2}


def _json(value: Any, field: str = "value") -> None:
    if value is None or isinstance(value, (str, bool, int)): return
    if isinstance(value, float):
        if not math.isfinite(value): raise EvaluationRequestError(f"{field} must be finite JSON")
        return
    if isinstance(value, list):
        for item in value: _json(item, field)
        return
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value): raise EvaluationRequestError(f"{field} object keys must be strings")
        for item in value.values(): _json(item, field)
        return
    raise EvaluationRequestError(f"{field} must be JSON")


def _canonical(value: Any) -> str:
    _json(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _text(value: Any, field: str, *, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.encode("utf-8")) > limit:
        raise EvaluationRequestError(f"{field} must be nonempty bounded text")
    return value


def _digest(value: Any, field: str) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(char not in _HASH for char in value.lower()):
        raise EvaluationRequestError(f"{field} must be a SHA-256 hash")
    return value.lower()


def _root(project: str | os.PathLike[str]) -> Path:
    return Path(project).resolve()


def _bound_file(root: Path, ref: Any, field: str) -> tuple[Path, dict[str, str], Any]:
    if not isinstance(ref, Mapping) or set(ref) != {"path", "sha256"}:
        raise EvaluationRequestError(f"{field} must contain exact path and sha256")
    name = _text(ref.get("path"), f"{field}.path")
    candidate = Path(name)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise EvaluationRequestError(f"{field}.path must be project-relative")
    raw = root / candidate
    probe = raw
    while probe != root:
        if probe.is_symlink(): raise EvaluationRequestError(f"{field}.path must not traverse a symlink")
        probe = probe.parent
    resolved = raw.resolve()
    if not resolved.is_relative_to(root) or resolved.is_symlink() or not resolved.is_file():
        raise EvaluationRequestError(f"{field}.path must be an existing regular project file")
    expected = _digest(ref.get("sha256"), f"{field}.sha256")
    observed = hashlib.sha256(resolved.read_bytes()).hexdigest()
    if observed != expected: raise EvaluationRequestError(f"{field} hash is stale")
    try: data = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise EvaluationRequestError(f"{field} must be JSON") from exc
    _json(data, field)
    return resolved, {"path": candidate.as_posix(), "sha256": expected}, data


def _prerequisites(root: Path, manifest: Mapping[str, Any], task_id: str, route: str) -> tuple[dict[str, Any], dict[str, str], dict[str, Any]]:
    prerequisites = manifest.get("prerequisites")
    if not isinstance(prerequisites, Mapping) or set(prerequisites) != {"quality_anchors", "task_fixtures", "route_qualifications"}:
        raise EvaluationRequestError("manifest prerequisites must declare quality_anchors, task_fixtures, and route_qualifications")
    anchors = prerequisites["quality_anchors"]
    if not isinstance(anchors, list) or not anchors:
        raise EvaluationRequestError("quality_anchors must be a nonempty hash-bound file list")
    bound_anchors = []
    for index, ref in enumerate(anchors):
        _, bound, data = _bound_file(root, ref, f"quality_anchors[{index}]")
        if not isinstance(data, Mapping) or data.get("status") != "approved":
            raise EvaluationRequestError("quality anchor file is not approved")
        bound_anchors.append(bound)
    fixtures = prerequisites["task_fixtures"]
    if not isinstance(fixtures, Mapping) or task_id not in fixtures:
        raise EvaluationRequestError("exact task fixture is missing from prerequisites")
    _, fixture, fixture_data = _bound_file(root, fixtures[task_id], f"task_fixtures.{task_id}")
    if not isinstance(fixture_data, Mapping) or fixture_data.get("kind") != "executable-task-fixture" or fixture_data.get("task_id") != task_id:
        raise EvaluationRequestError("exact task fixture is not an executable fixture for this task")
    qualifications = prerequisites["route_qualifications"]
    if not isinstance(qualifications, Mapping) or route not in qualifications:
        raise EvaluationRequestError("route qualification is missing")
    qualification = qualifications[route]
    if not isinstance(qualification, Mapping) or set(qualification) != {"model", "effort", "evidence"}:
        raise EvaluationRequestError("route qualification must declare exact model, effort, and evidence")
    model = _text(qualification.get("model"), "route qualification model", limit=128)
    effort = _text(qualification.get("effort"), "route qualification effort", limit=64)
    if model not in _FRONTIER:
        raise EvaluationRequestError("frontier evaluation qualification must name gpt-5.6-sol or gpt-6-astra")
    _, qualification_ref, qualification_data = _bound_file(root, qualification.get("evidence"), f"route_qualifications.{route}.evidence")
    if not isinstance(qualification_data, Mapping) or qualification_data.get("status") != "qualified" or qualification_data.get("route") != route or qualification_data.get("model") != model or qualification_data.get("effort") != effort:
        raise EvaluationRequestError("route qualification evidence does not match the declared route/model/effort")
    return {"quality_anchors": bound_anchors, "route_qualification": qualification_ref}, fixture, {"model": model, "effort": effort}


def _authorization(value: Any, *, evaluation_id: str, manifest_hash: str, task_id: str, seed: Any, route: str, fixture_hash: str) -> dict[str, Any]:
    required = {"schema_version", "kind", "evaluation_id", "manifest_hash", "task_id", "seed", "route", "fixture_hash", "approved", "rationale"}
    if not isinstance(value, Mapping) or set(value) != required:
        raise EvaluationRequestError("authorization must use the exact evaluation authorization fields")
    if type(value.get("schema_version")) is not int or value.get("schema_version") != 1 or value.get("kind") != "routing-evaluation-authorization" or value.get("approved") is not True:
        raise EvaluationRequestError("authorization must be approved routing-evaluation-authorization v1")
    if (_text(value.get("evaluation_id"), "authorization evaluation_id", limit=128) != evaluation_id or
            _digest(value.get("manifest_hash"), "authorization manifest_hash") != manifest_hash or
            _text(value.get("task_id"), "authorization task_id", limit=128) != task_id or
            value.get("seed") != seed or _text(value.get("route"), "authorization route", limit=128) != route or
            _digest(value.get("fixture_hash"), "authorization fixture_hash") != fixture_hash):
        raise EvaluationRequestError("authorization does not match exact evaluation row")
    _text(value.get("rationale"), "authorization rationale", limit=512)
    return copy.deepcopy(dict(value))


def prepare_evaluation_request(project: str | os.PathLike[str], manifest: Mapping[str, Any], authorization: Mapping[str, Any], task_id: str, seed: Any, route: str, packet: Mapping[str, Any]) -> dict[str, Any]:
    """Prepare one authorized frontier evaluation host-dispatch request.

    This is deliberately separate from ``Runtime.request`` and ``HostAdapter``.
    A caller must later dispatch it through an approved benchmark host.
    """
    root = _root(project); _json(manifest, "manifest"); _json(authorization, "authorization")
    if not isinstance(manifest, Mapping) or not isinstance(authorization, Mapping):
        raise EvaluationRequestError("manifest and authorization must be objects")
    if type(manifest.get("schema_version")) is not int or manifest.get("schema_version") != 1:
        raise EvaluationRequestError("manifest schema_version must be integer 1")
    seeds = manifest.get("seeds")
    if not isinstance(seeds, list) or not seeds or any(type(item) is not int or not 0 <= item < 2**64 for item in seeds) or len(set(seeds)) != len(seeds):
        raise EvaluationRequestError("manifest seeds must be unique unsigned integer values")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise EvaluationRequestError("evaluation seed must be an unsigned integer")
    evaluation_id = _text(manifest.get("evaluation_id"), "manifest evaluation_id", limit=128)
    manifest_hash = _hash(manifest)
    if not isinstance(route, str) or route not in _ROUTES: raise EvaluationRequestError("only baseline_frontier or new_frontier_ablation can prepare a frontier evaluation request")
    rows = {row["run_id"]: row for row in expand_matrix(manifest)}
    run_id = f"{route}:{task_id}:{seed}"
    row = rows.get(run_id)
    if row is None or row["route"] != route or row["task_id"] != task_id or row["seed"] != seed:
        raise EvaluationRequestError("route/task/seed is not an exact expanded evaluation row")
    budget = manifest.get("task_budget")
    if not isinstance(budget, Mapping) or dict(budget) != _BOUNDARIES:
        raise EvaluationRequestError("evaluation request requires fixed 1200-second and two-repair boundaries")
    prerequisite_refs, fixture, qualification = _prerequisites(root, manifest, task_id, route)
    approved = _authorization(authorization, evaluation_id=evaluation_id, manifest_hash=manifest_hash, task_id=task_id,
                               seed=seed, route=route, fixture_hash=fixture["sha256"])
    if not isinstance(packet, Mapping): raise EvaluationRequestError("evaluation packet must be an object")
    supplied_packet = dict(packet)
    _json(supplied_packet, "evaluation packet")
    if packet_hash(supplied_packet) != supplied_packet.get("packet_hash"):
        raise EvaluationRequestError("evaluation packet hash is missing or mismatched")
    request = {
        "schema_version": 1, "kind": "evaluation-host-dispatch-request", "dispatch": "host_required",
        "quality_status": "uninspected", "evaluation_id": evaluation_id, "manifest_hash": manifest_hash,
        "authorization": approved, "authorization_hash": _hash(approved), "run": copy.deepcopy(row),
        "fixture": fixture, "route": {"name": route, **qualification, "qualification_evidence": prerequisite_refs["route_qualification"]},
        "quality_anchors": prerequisite_refs["quality_anchors"], "packet": copy.deepcopy(supplied_packet),
        "packet_hash": supplied_packet["packet_hash"], "boundaries": dict(_BOUNDARIES),
    }
    request["request_hash"] = _hash(request)
    return request


def validate_evaluation_response(request: Mapping[str, Any], response: Mapping[str, Any]) -> dict[str, Any]:
    """Validate observed host telemetry and evidence references, never quality."""
    _json(request, "evaluation request"); _json(response, "evaluation response")
    if not isinstance(request, Mapping) or request.get("kind") != "evaluation-host-dispatch-request":
        raise EvaluationRequestError("invalid evaluation dispatch request")
    if request.get("request_hash") != _hash({key: value for key, value in request.items() if key != "request_hash"}):
        raise EvaluationRequestError("evaluation dispatch request hash is stale")
    required = {"completed", "request_hash", "actual_model", "actual_effort", "telemetry", "latency_ms", "active_seconds", "repair_cycles", "output_evidence"}
    if not isinstance(response, Mapping) or set(response) != required or response.get("completed") is not True:
        raise EvaluationRequestError("evaluation response must be a completed exact response object")
    if response.get("request_hash") != request.get("request_hash"):
        raise EvaluationRequestError("evaluation response request hash mismatch")
    route = request.get("route") if isinstance(request.get("route"), Mapping) else {}
    if response.get("actual_model") != route.get("model") or response.get("actual_effort") != route.get("effort"):
        raise EvaluationRequestError("actual model or effort does not match qualified evaluation route")
    telemetry = response.get("telemetry")
    if not isinstance(telemetry, Mapping) or set(telemetry) != {"input_tokens", "output_tokens", "total_tokens"}:
        raise EvaluationRequestError("evaluation telemetry must contain exact token fields")
    counts = [telemetry[name] for name in ("input_tokens", "output_tokens", "total_tokens")]
    if any(value is not None and (type(value) is not int or value < 0) for value in counts):
        raise EvaluationRequestError("evaluation token telemetry must be nonnegative integers or null")
    if all(type(value) is int for value in counts[:2]) and counts[2] is not None and counts[2] != counts[0] + counts[1]:
        raise EvaluationRequestError("evaluation total tokens is inconsistent")
    if response.get("latency_ms") is not None and (type(response["latency_ms"]) is not int or response["latency_ms"] < 0):
        raise EvaluationRequestError("evaluation latency must be a nonnegative integer or null")
    for field, cap in _BOUNDARIES.items():
        value = response.get("active_seconds" if field == "max_active_seconds" else "repair_cycles")
        valid_type = type(value) in (int, float) if field == "max_active_seconds" else type(value) is int
        if not valid_type or value < 0 or value > cap:
            raise EvaluationRequestError("evaluation response exceeded fixed boundaries")
    refs = response.get("output_evidence")
    if not isinstance(refs, list) or not refs:
        raise EvaluationRequestError("evaluation response must provide nonempty output evidence references")
    seen = set(); normalized = []
    for index, ref in enumerate(refs):
        if not isinstance(ref, Mapping) or set(ref) != {"path", "sha256"}:
            raise EvaluationRequestError("output evidence references must contain only path and sha256")
        name = _text(ref.get("path"), f"output_evidence[{index}].path")
        candidate = Path(name)
        if candidate.is_absolute() or ".." in candidate.parts or name in seen:
            raise EvaluationRequestError("output evidence paths must be unique project-relative references")
        seen.add(name); normalized.append({"path": candidate.as_posix(), "sha256": _digest(ref.get("sha256"), f"output_evidence[{index}].sha256")})
    return {"schema_version": 1, "kind": "evaluation-host-dispatch-response", "status": "completed_uninspected",
            "request_hash": request["request_hash"], "actual_model": response["actual_model"], "actual_effort": response["actual_effort"],
            "telemetry": dict(telemetry), "latency_ms": response["latency_ms"], "active_seconds": response["active_seconds"],
            "repair_cycles": response["repair_cycles"], "output_evidence": normalized, "quality_status": "uninspected"}
