"""Canonical, lossless semantic preference and correction operations."""
from __future__ import annotations

import copy
import json
from typing import Any, Mapping

SCHEMA_VERSION = 1
SCOPES = {"project", "theme", "topology"}
TOKENS = {"color", "type", "spacing", "density", "anchors", "scroll", "motion"}
CORRECTION_STATUSES = {"open", "proposed", "resolved", "rejected"}


def default_document() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "scopes": {scope: {"tokens": {}} for scope in sorted(SCOPES)}, "history": []}


def _json(value: Any, path: str = "$") -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError(f"{path} must be finite")
        return
    if isinstance(value, list):
        for i, item in enumerate(value): _json(item, f"{path}[{i}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str): raise ValueError(f"{path} keys must be strings")
            _json(item, f"{path}.{key}")
        return
    raise ValueError(f"{path} has invalid JSON type")


def validate_document(document: Any) -> dict[str, Any]:
    if not isinstance(document, dict): raise ValueError("preference document must be an object")
    _json(document)
    if type(document.get("schema_version")) is not int or document.get("schema_version") != SCHEMA_VERSION: raise ValueError("schema_version must be integer 1")
    scopes = document.get("scopes")
    if not isinstance(scopes, dict): raise ValueError("scopes must be an object")
    for scope in SCOPES:
        if scope not in scopes or not isinstance(scopes[scope], dict): raise ValueError(f"scopes.{scope} must be an object")
        tokens = scopes[scope].get("tokens", {})
        if not isinstance(tokens, dict): raise ValueError(f"scopes.{scope}.tokens must be an object")
        for token in tokens:
            if token not in TOKENS: raise ValueError(f"unsupported token: {token}")
    if "history" in document and not isinstance(document["history"], list): raise ValueError("history must be an array")
    return document


def apply_edit(document: Mapping[str, Any], *, scope: str, token: str, value: Any, reason: str = "") -> dict[str, Any]:
    if scope not in SCOPES: raise ValueError(f"scope must be one of {sorted(SCOPES)}")
    if token not in TOKENS: raise ValueError(f"token must be one of {sorted(TOKENS)}")
    result = copy.deepcopy(dict(document)); validate_document(result); _json(value, "value")
    scopes = result["scopes"]; scope_data = scopes[scope]
    before = copy.deepcopy(scope_data.get("tokens", {}).get(token))
    present = token in scope_data.get("tokens", {})
    scope_data.setdefault("tokens", {})[token] = copy.deepcopy(value)
    result.setdefault("history", []).append({"scope": scope, "token": token, "before": before, "before_present": present, "after": copy.deepcopy(value), "reason": reason})
    return result


def undo(document: Mapping[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(dict(document)); validate_document(result)
    history = result.setdefault("history", [])
    if not history: return result
    edit = history.pop()
    if "reset" in edit:
        if not isinstance(edit.get("before_scopes"), dict):
            raise ValueError("legacy reset history cannot be undone without snapshot")
        for scope, tokens in edit["before_scopes"].items():
            if scope not in SCOPES: raise ValueError("invalid history scope")
            result["scopes"][scope]["tokens"] = copy.deepcopy(tokens)
        return validate_document(result)
    if edit.get("scope") not in SCOPES or edit.get("token") not in TOKENS:
        raise ValueError("invalid edit history")
    tokens = result["scopes"][edit["scope"]].setdefault("tokens", {})
    if not edit.get("before_present", edit.get("before") is not None): tokens.pop(edit["token"], None)
    else: tokens[edit["token"]] = copy.deepcopy(edit["before"])
    return result


def reset(document: Mapping[str, Any], scope: str | None = None) -> dict[str, Any]:
    result = copy.deepcopy(dict(document)); validate_document(result)
    targets = [scope] if scope else sorted(SCOPES)
    before_scopes = {}
    for name in targets:
        if name not in SCOPES: raise ValueError(f"scope must be one of {sorted(SCOPES)}")
        before_scopes[name] = copy.deepcopy(result["scopes"][name].get("tokens", {}))
        result["scopes"][name]["tokens"] = {}
    result.setdefault("history", []).append({"reset": targets, "before_scopes": before_scopes})
    return result


def export_document(document: Mapping[str, Any]) -> str:
    validate_document(document)
    return json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def reload_document(payload: str | bytes | Mapping[str, Any]) -> dict[str, Any]:
    value = json.loads(payload) if isinstance(payload, (str, bytes)) else copy.deepcopy(dict(payload))
    validate_document(value)
    return value


def normalize_correction(value: Mapping[str, Any]) -> dict[str, Any]:
    required = ("target", "state", "observation", "expected_result", "preference_or_requirement", "scope", "status")
    if not isinstance(value, Mapping): raise ValueError("correction must be an object")
    result = {key: value.get(key) for key in required}
    for key in required:
        if not isinstance(result[key], str) or not result[key].strip(): raise ValueError(f"correction.{key} must be non-empty")
    if result["scope"] not in SCOPES: raise ValueError(f"correction.scope must be one of {sorted(SCOPES)}")
    if result["status"] not in CORRECTION_STATUSES: raise ValueError(f"correction.status must be one of {sorted(CORRECTION_STATUSES)}")
    if result["preference_or_requirement"] not in {"preference", "requirement"}:
        raise ValueError("correction must be a preference or requirement")
    if result["status"] == "resolved" and not value.get("resolution_evidence"):
        raise ValueError("resolved correction requires resolution evidence")
    for key, item in value.items():
        if key not in result: result[key] = copy.deepcopy(item)
    return result


def resolve_correction(correction: Mapping[str, Any], evidence: Mapping[str, Any], root: str) -> dict[str, Any]:
    from .evidence import verify_evidence
    result = normalize_correction(correction)
    if evidence.get("target") != result["target"] or evidence.get("state") != result["state"]:
        raise ValueError("resolution evidence target/state does not match correction")
    if verify_evidence(root, evidence)["status"] != "passed":
        raise ValueError("resolution requires current passed hash-bound evidence")
    result["status"] = "resolved"
    result["resolution_evidence"] = copy.deepcopy(dict(evidence))
    return result
