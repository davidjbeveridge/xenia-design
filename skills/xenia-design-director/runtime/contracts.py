"""Dependency-free, strict JSON contracts for the Xenia runtime (schema v1)."""
from __future__ import annotations
import copy, hashlib, json, math, re
from typing import Any, Dict, List, Mapping, NotRequired, Optional, TypedDict, Union

SCHEMA_VERSION = 1
STAGE_STATUSES = {"pending", "ready", "running", "passed", "failed", "blocked", "stale"}
_AMBITION = {"standard", "showcase", "frontier"}
_FIDELITY = {"strict", "evolve", "open"}
_FREEDOM = {"constrained", "broad"}
_MEDIA = {"web", "slides", "documents", "images", "video", "audio"}
_EXECUTION = {"deterministic", "host", "local"}
_INSPECTION = {"uninspected", "passed", "failed"}
_HASH = re.compile(r"^[0-9a-fA-F]{64}$")

class Intent(TypedDict):
    schema_version: int
    audience: str
    outcome: str
    ambition: str
    identity_fidelity: str
    experience_freedom: str
    media: List[str]
    constraints: List[str]
    claims: List[str]
    preferences: Dict[str, Any]
    protected_strengths: List[str]
    representation_constraints: Dict[str, Union[str, List[str]]]

class Stage(TypedDict):
    schema_version: int
    id: str
    deps: List[str]
    inputs: List[str]
    execution_class: str
    budget: Dict[str, Union[int, float]]
    outputs: List[str]
    checks: List[str]
    status: str

class Packet(TypedDict):
    schema_version: int
    id: str
    stage_id: str
    kind: str
    payload: Any
    provenance: NotRequired[Dict[str, Any]]
    usage: NotRequired[Optional[Dict[str, Any]]]

class Receipt(TypedDict):
    schema_version: int
    id: str
    packet_id: str
    stage_id: str
    status: str
    outputs: List[str]
    tool: Optional[str]
    model: Optional[str]
    availability: Dict[str, Any]
    timing: Dict[str, Union[int, float]]
    usage: Optional[Dict[str, Any]]
    input_hash: str
    output_hash: str

class Evidence(TypedDict):
    schema_version: int
    id: str
    kind: str
    source: str
    claim: str
    artifact: str
    artifact_hash: str
    medium: str
    source_hash: str
    renderer: str
    inspection_status: str
    verified: NotRequired[bool]
    viewport: NotRequired[str]
    page: NotRequired[str]
    state: NotRequired[str]
    time: NotRequired[Union[int, float]]

class Correction(TypedDict):
    schema_version: int
    id: str
    target: str
    observation: str
    action: str
    evidence: Any
    status: str

class Direction(TypedDict):
    schema_version: int
    id: str
    objective: str
    media: str
    axes: Dict[str, List[str]]
    constraints: List[str]
    protected_strengths: List[str]
    data_hash: str
    parent_hash: Optional[str]
    status: str

class Experiment(TypedDict):
    schema_version: int
    id: str
    direction_hash: str
    seed: int
    candidates: List[Dict[str, Any]]
    selected_ids: List[str]
    status: str

class Critic(TypedDict):
    schema_version: int
    id: str
    target_hash: str
    round: int
    evidence: List[Dict[str, Any]]
    decision: str
    inspection_status: str

_REQUIRED = {
    "Intent": ("schema_version", "audience", "outcome", "ambition", "identity_fidelity", "experience_freedom", "media", "constraints", "claims", "preferences", "protected_strengths", "representation_constraints"),
    "Stage": ("schema_version", "id", "deps", "inputs", "execution_class", "budget", "outputs", "checks", "status"),
    "Packet": ("schema_version", "id", "stage_id", "kind", "payload"),
    "Receipt": ("schema_version", "id", "packet_id", "stage_id", "status", "outputs", "tool", "model", "availability", "timing", "usage", "input_hash", "output_hash"),
    "Evidence": ("schema_version", "id", "kind", "source", "claim", "artifact", "source_hash", "artifact_hash", "medium", "renderer", "inspection_status"),
    "Correction": ("schema_version", "id", "target", "observation", "action", "evidence", "status"),
    "Direction": ("schema_version", "id", "objective", "media", "axes", "constraints", "protected_strengths", "data_hash", "parent_hash", "status"),
    "Experiment": ("schema_version", "id", "direction_hash", "seed", "candidates", "selected_ids", "status"),
    "Critic": ("schema_version", "id", "target_hash", "round", "evidence", "decision", "inspection_status"),
}
_KINDS = set(_REQUIRED)
_REPRESENTATION_KEYS = {"construction", "realism", "material", "camera", "continuity", "forbidden_shortcuts"}
_LEGACY_IMPORT_KINDS = {"Intent", "Stage", "Evidence", "ProviderState", "Runbook", "Experiment", "Critic"}
_PROVIDER_MEDIA = ("image", "video", "music")

def _json_value(value: Any, path: str = "$") -> None:
    if value is None or isinstance(value, (str, bool, int)): return
    if isinstance(value, float):
        if not math.isfinite(value): raise ValueError(f"{path} must be a finite number")
        return
    if isinstance(value, list):
        for i, item in enumerate(value): _json_value(item, f"{path}[{i}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str): raise ValueError(f"{path} object keys must be strings")
            _json_value(item, f"{path}.{key}")
        return
    raise ValueError(f"{path} has invalid JSON type {type(value).__name__}")

def _nonempty(value: Any, field: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not value.strip(): errors.append(f"{field} must be a non-empty string")

def _strings(value: Any, field: str, errors: list[str], *, unique: bool = False) -> None:
    if not isinstance(value, list):
        errors.append(f"{field} must be an array of non-empty strings"); return
    for i, item in enumerate(value):
        if not isinstance(item, str) or not item.strip(): errors.append(f"{field}[{i}] must be a non-empty string")
    if unique and all(isinstance(x, str) for x in value) and len(value) != len(set(value)): errors.append(f"{field} must contain unique values")

def _enum(value: Any, field: str, allowed: set[str], errors: list[str]) -> None:
    if not isinstance(value, str) or value not in allowed: errors.append(f"{field} must be one of {sorted(allowed)}")

def _positive_number(value: Any, field: str, errors: list[str]) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0: errors.append(f"{field} must be a positive finite number")

def _nonnegative_number(value: Any, field: str, errors: list[str]) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0: errors.append(f"{field} must be a non-negative finite number")

def validate(kind: str, data: Any) -> Any:
    """Validate and return the original dictionary; no coercion is performed."""
    if kind not in _KINDS: raise ValueError(f"unknown contract kind: {kind!r}")
    if not isinstance(data, dict): raise ValueError("contract must be a JSON object")
    _json_value(data)
    errors = [f"missing required field: {f}" for f in _REQUIRED[kind] if f not in data]
    if type(data.get("schema_version")) is not int or data.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version must be integer 1")
    if kind == "Intent":
        for f in ("audience", "outcome"): _nonempty(data.get(f), f, errors)
        _enum(data.get("ambition"), "ambition", _AMBITION, errors)
        _enum(data.get("identity_fidelity"), "identity_fidelity", _FIDELITY, errors)
        _enum(data.get("experience_freedom"), "experience_freedom", _FREEDOM, errors)
        _strings(data.get("media"), "media", errors, unique=True)
        if data.get("media") == []: errors.append("media must not be empty")
        if isinstance(data.get("media"), list):
            for i, item in enumerate(data["media"]):
                if not isinstance(item, str) or item not in _MEDIA: errors.append(f"media[{i}] must be one of {sorted(_MEDIA)}")
        for f in ("constraints", "claims", "protected_strengths"): _strings(data.get(f), f, errors)
        if not isinstance(data.get("preferences"), dict): errors.append("preferences must be an object")
        rep = data.get("representation_constraints")
        if not isinstance(rep, dict): errors.append("representation_constraints must be an object")
        else:
            for key, value in rep.items():
                if key not in _REPRESENTATION_KEYS: errors.append(f"representation_constraints.{key} is not an allowed field")
                elif not isinstance(value, str) and not (isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value)): errors.append(f"representation_constraints.{key} must be a string or string array")
    elif kind == "Stage":
        _nonempty(data.get("id"), "id", errors); _strings(data.get("deps"), "deps", errors, unique=True)
        for f in ("inputs", "outputs", "checks"): _strings(data.get(f), f, errors)
        _enum(data.get("execution_class"), "execution_class", _EXECUTION, errors)
        budget = data.get("budget")
        if not isinstance(budget, dict): errors.append("budget must be an object")
        else:
            for f in ("max_active_seconds", "max_attempts"):
                if f not in budget: errors.append(f"budget missing required field: {f}")
            if "max_active_seconds" in budget: _positive_number(budget["max_active_seconds"], "budget.max_active_seconds", errors)
            if "max_attempts" in budget and (isinstance(budget["max_attempts"], bool) or not isinstance(budget["max_attempts"], int) or budget["max_attempts"] <= 0): errors.append("budget.max_attempts must be a positive integer")
        _enum(data.get("status"), "status", STAGE_STATUSES, errors)
    elif kind == "Packet":
        for f in ("id", "stage_id", "kind"): _nonempty(data.get(f), f, errors)
    elif kind == "Receipt":
        for f in ("id", "packet_id", "stage_id", "status"): _nonempty(data.get(f), f, errors)
        _strings(data.get("outputs"), "outputs", errors)
        for f in ("tool", "model"):
            if data.get(f) is not None and not isinstance(data.get(f), str): errors.append(f"{f} must be a string or null")
        if not isinstance(data.get("availability"), dict): errors.append("availability must be an object")
        timing = data.get("timing")
        if not isinstance(timing, dict): errors.append("timing must be an object")
        else:
            for f, value in timing.items(): _nonnegative_number(value, f"timing.{f}", errors)
        if data.get("usage") is not None and not isinstance(data.get("usage"), dict): errors.append("usage must be an object or null")
        for f in ("input_hash", "output_hash"):
            if not isinstance(data.get(f), str) or not _HASH.fullmatch(data[f]): errors.append(f"{f} must be a 64-character hexadecimal hash")
    elif kind == "Evidence":
        for f in ("id", "kind", "source", "claim", "artifact", "medium", "renderer"): _nonempty(data.get(f), f, errors)
        for f in ("source_hash", "artifact_hash"):
            if not isinstance(data.get(f), str) or not _HASH.fullmatch(data[f]): errors.append(f"{f} must be a 64-character hexadecimal hash")
        _enum(data.get("inspection_status"), "inspection_status", _INSPECTION, errors)
        if "verified" in data and not isinstance(data["verified"], bool): errors.append("verified must be a boolean")
        if data.get("verified") is True and (not data.get("source_hash") or data.get("inspection_status") != "passed"): errors.append("verified evidence requires provenance and inspection_status='passed'")
        if "time" in data: _nonnegative_number(data["time"], "time", errors)
    elif kind == "Correction":
        for f in ("id", "target", "observation", "action", "status"): _nonempty(data.get(f), f, errors)
    elif kind == "Direction":
        for f in ("id", "objective"): _nonempty(data.get(f), f, errors)
        _enum(data.get("media"), "media", _MEDIA, errors)
        axes = data.get("axes")
        if not isinstance(axes, dict) or not axes or len(axes) > 16: errors.append("axes must be a bounded object")
        elif any(not isinstance(k, str) or not k.strip() or not isinstance(v, list) or not 1 <= len(v) <= 16 or any(not isinstance(x, str) or not x.strip() for x in v) for k, v in axes.items()): errors.append("axes values must be bounded string arrays")
        _strings(data.get("constraints"), "constraints", errors, unique=True)
        _strings(data.get("protected_strengths"), "protected_strengths", errors, unique=True)
        for field in ("data_hash", "parent_hash"):
            value = data.get(field)
            if value is not None and (not isinstance(value, str) or not _HASH.fullmatch(value)): errors.append(f"{field} must be a SHA256 hash or null")
        if not isinstance(data.get("data_hash"), str) or not _HASH.fullmatch(data["data_hash"]): errors.append("data_hash must be a SHA256 hash")
        _enum(data.get("status"), "status", {"proposed", "selected", "rejected"}, errors)
    elif kind == "Experiment":
        _nonempty(data.get("id"), "id", errors)
        if not isinstance(data.get("direction_hash"), str) or not _HASH.fullmatch(data["direction_hash"]): errors.append("direction_hash must be a SHA256 hash")
        seed = data.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**64: errors.append("seed must be an unsigned 64-bit integer")
        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not 1 <= len(candidates) <= 64 or any(not isinstance(x, dict) or not isinstance(x.get("id"), str) or not x.get("id") or not isinstance(x.get("data_hash"), str) or not _HASH.fullmatch(x["data_hash"]) for x in candidates): errors.append("candidates must contain 1 to 64 hash-bound objects")
        selected = data.get("selected_ids")
        _strings(selected, "selected_ids", errors, unique=True)
        if isinstance(selected, list) and len(selected) > 6: errors.append("selected_ids must contain at most 6 candidates")
        if isinstance(candidates, list) and isinstance(selected, list):
            ids = [x.get("id") for x in candidates if isinstance(x, dict)]
            if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)): errors.append("candidate ids must be unique nonempty strings")
            elif all(isinstance(item, str) for item in selected) and not set(selected) <= set(ids): errors.append("selected_ids must reference candidates")
        _enum(data.get("status"), "status", {"planned", "running", "complete", "failed"}, errors)
    elif kind == "Critic":
        _nonempty(data.get("id"), "id", errors)
        if not isinstance(data.get("target_hash"), str) or not _HASH.fullmatch(data["target_hash"]): errors.append("target_hash must be a SHA256 hash")
        round_value = data.get("round")
        if isinstance(round_value, bool) or not isinstance(round_value, int) or not 1 <= round_value <= 2: errors.append("round must be an integer from 1 to 2")
        evidence = data.get("evidence")
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 16: errors.append("evidence must contain 1 to 16 records")
        elif any(not isinstance(item, dict) or not isinstance(item.get("kind"), str) or item.get("kind") not in {"render", "functional", "regression", "human"} or not isinstance(item.get("artifact_hash"), str) or not _HASH.fullmatch(item["artifact_hash"]) or not isinstance(item.get("inspection_status"), str) or item.get("inspection_status") not in _INSPECTION for item in evidence): errors.append("critic evidence must be typed hash-bound inspection records")
        _enum(data.get("decision"), "decision", {"continue", "revise", "stop"}, errors)
        _enum(data.get("inspection_status"), "inspection_status", _INSPECTION, errors)
        if data.get("inspection_status") == "passed" and isinstance(evidence, list) and any(item.get("inspection_status") != "passed" for item in evidence if isinstance(item, dict)): errors.append("passed critic requires all evidence to be passed")
    if errors: raise ValueError("; ".join(errors))
    return data

def canonical_hash(data: Any) -> str:
    _json_value(data)
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def import_legacy(kind: str, data: Mapping[str, Any]) -> Dict[str, Any]:
    """Return an explicit, never-valid legacy envelope preserving every field."""
    if kind not in _KINDS: raise ValueError(f"unknown contract kind: {kind!r}")
    if not isinstance(data, dict): raise ValueError("legacy record must be a JSON object")
    _json_value(data)
    original = copy.deepcopy(dict(data))
    errors: list[str] = ["legacy record requires explicit migration"]
    try: validate(kind, data)
    except ValueError as exc: errors.append(str(exc))
    return {"schema_version": SCHEMA_VERSION, "contract": kind, "valid": False, "original": original, "validation_errors": errors}


def migrate_legacy(kind: str, data: Mapping[str, Any], *, source_hash: str) -> Dict[str, Any]:
    """Make a local, hash-bound import receipt without granting old records proof.

    Only complete current Intent/Stage records and the established provider
    preference shapes have a converted payload.  Evidence and the legacy
    runbook/experiment/critic formats are retained verbatim for review.
    """
    if kind not in _LEGACY_IMPORT_KINDS: raise ValueError(f"unknown legacy import kind: {kind}")
    if not isinstance(data, dict): raise ValueError("legacy record must be a JSON object")
    _json_value(data)
    if not isinstance(source_hash, str) or not _HASH.fullmatch(source_hash):
        raise ValueError("source_hash must be a 64-character hexadecimal hash")
    original = copy.deepcopy(dict(data)); warnings: list[str] = []
    converted: Dict[str, Any] | None = None
    status = "preserved_only"
    if kind in {"Intent", "Stage"}:
        try:
            validate(kind, data)
        except ValueError as exc:
            warnings.append(f"legacy {kind} is not a complete current contract: {exc}")
        else:
            converted = {kind.lower(): copy.deepcopy(dict(data))}
            status = "converted"
    elif kind == "ProviderState":
        section = data.get("providers")
        source = section if isinstance(section, dict) else data
        providers = {medium: source[medium] for medium in _PROVIDER_MEDIA
                     if isinstance(source.get(medium), str) and source[medium].strip()}
        if not providers:
            warnings.append("no known provider identifiers were found")
        meta_source = data.get("provider_meta")
        metadata = {medium: copy.deepcopy(meta_source[medium]) for medium in providers
                    if isinstance(meta_source, dict) and isinstance(meta_source.get(medium), dict)}
        unknown = set(source) - set(_PROVIDER_MEDIA)
        if unknown: warnings.append("unknown provider fields retained only in original")
        converted = {"providers": providers, "provider_meta": metadata}
        status = "converted" if providers else "preserved_only"
    elif kind == "Evidence":
        warnings.append("legacy evidence is preserved as unverified and cannot satisfy an evidence gate")
    else:
        warnings.append(f"no safe automatic mapping is registered for legacy {kind.lower()} records")
    return {"schema_version": SCHEMA_VERSION, "record_type": "legacy-import-receipt", "kind": kind,
            "source_hash": source_hash.lower(), "migration_status": status,
            "conversion_warnings": warnings, "proof_status": "unverified",
            "converted": converted, "original": original}

from_legacy = import_legacy
migrate_legacy_record = migrate_legacy
