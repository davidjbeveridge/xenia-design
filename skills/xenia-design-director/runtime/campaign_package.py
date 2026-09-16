"""Read-only gate for a strictly schema- and hash-bound campaign package."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any

from .campaign import MEDIUMS, validate_campaign
from .evidence import file_hash, gate as evidence_gate, verify_evidence

_HASH = re.compile(r"^[0-9a-f]{64}$")
_RIGHTS = {"owned", "licensed", "public-domain"}
_REVIEW = {"passed", "failed", "uninspected"}
_MAX_ITEMS = 32
_MAX_JSON_MEMBERS = 1_024
_MAX_JSON_TEXT = 16_384


class PackageSchemaError(ValueError):
    pass


def _json_value(value: Any, path: str = "package") -> None:
    """Accept JSON values only: no tuples, non-string keys, or non-finite floats."""
    if value is None or isinstance(value, (bool, int)):
        return
    if isinstance(value, str):
        if len(value) > _MAX_JSON_TEXT:
            raise PackageSchemaError(f"{path} contains an oversized string")
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PackageSchemaError(f"{path} must contain finite JSON numbers")
        return
    if isinstance(value, list):
        if len(value) > _MAX_JSON_MEMBERS:
            raise PackageSchemaError(f"{path} contains too many array items")
        for index, item in enumerate(value):
            _json_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        if len(value) > _MAX_JSON_MEMBERS:
            raise PackageSchemaError(f"{path} contains too many object fields")
        for key, item in value.items():
            if not isinstance(key, str):
                raise PackageSchemaError(f"{path} object keys must be strings")
            _json_value(item, f"{path}.{key}")
        return
    raise PackageSchemaError(f"{path} must contain JSON objects, arrays, or primitives")


def _text(value: Any, path: str, *, maximum: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise PackageSchemaError(f"{path} must be a nonempty string of at most {maximum} characters")
    return value


def _relative(value: Any, path: str) -> str:
    value = _text(value, path)
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise PackageSchemaError(f"{path} must be project-relative")
    return candidate.as_posix()


def _array(value: Any, path: str, *, limit: int = _MAX_ITEMS, nonempty: bool = True) -> list[Any]:
    if not isinstance(value, list) or (nonempty and not value) or len(value) > limit:
        raise PackageSchemaError(f"{path} must be a {'nonempty ' if nonempty else ''}array of at most {limit} items")
    return value


def _hash(value: Any) -> str:
    _json_value(value)
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _path(root: Path, value: str, *, regular: bool = True) -> Path:
    relative = _relative(value, "package path")
    raw = root / relative
    probe = raw
    while probe != root:
        if probe.is_symlink():
            raise ValueError("package paths must not traverse symlinks")
        probe = probe.parent
    path = raw.resolve()
    if not path.is_relative_to(root):
        raise ValueError("package path escapes project")
    if regular and not path.is_file():
        raise ValueError(f"package file is missing: {relative}")
    return path


def _normalize(package: Any, evidence: Any, selected_media: Any) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    _json_value(package); _json_value(evidence); _json_value(selected_media)
    if not isinstance(package, dict) or set(package) != {"schema_version", "campaign", "source_refs", "medium_bindings", "semantic_review"}:
        raise PackageSchemaError("package must contain exactly schema_version, campaign, source_refs, medium_bindings, and semantic_review")
    if type(package["schema_version"]) is not int or package["schema_version"] != 1:
        raise PackageSchemaError("package.schema_version must be integer 1")
    if not isinstance(package["campaign"], dict):
        raise PackageSchemaError("package.campaign must be an object")
    if not isinstance(selected_media, list) or not selected_media or len(selected_media) > len(MEDIUMS):
        raise PackageSchemaError("selected_media must be a nonempty supported-media array")
    if any(not isinstance(item, str) or item not in MEDIUMS for item in selected_media) or len(set(selected_media)) != len(selected_media):
        raise PackageSchemaError("selected_media must be unique supported media")
    refs = _array(package["source_refs"], "package.source_refs")
    ref_ids: set[str] = set()
    for index, ref in enumerate(refs):
        path = f"package.source_refs[{index}]"
        if not isinstance(ref, dict) or set(ref) != {"id", "path", "sha256", "rights"}:
            raise PackageSchemaError(f"{path} must contain exactly id, path, sha256, and rights")
        ref_id = _text(ref["id"], f"{path}.id", maximum=128)
        if ref_id in ref_ids:
            raise PackageSchemaError("package.source_refs IDs must be unique")
        ref_ids.add(ref_id); _relative(ref["path"], f"{path}.path")
        if not isinstance(ref["sha256"], str) or not _HASH.fullmatch(ref["sha256"]):
            raise PackageSchemaError(f"{path}.sha256 must be a SHA-256 digest")
        if not isinstance(ref["rights"], str) or ref["rights"] not in _RIGHTS:
            raise PackageSchemaError(f"{path}.rights must be owned, licensed, or public-domain")
    bindings = package["medium_bindings"]
    if not isinstance(bindings, dict) or set(bindings) != set(selected_media):
        raise PackageSchemaError("medium_bindings must contain exactly the selected media")
    for medium, binding in bindings.items():
        if not isinstance(binding, dict) or set(binding) != {"source_ids", "artifact_paths", "adapter_receipt", "evidence_ids", "message_index"}:
            raise PackageSchemaError(f"medium_bindings.{medium} has an unsupported declaration")
        ids = _array(binding["source_ids"], f"medium_bindings.{medium}.source_ids")
        artifacts = _array(binding["artifact_paths"], f"medium_bindings.{medium}.artifact_paths")
        evidence_ids = _array(binding["evidence_ids"], f"medium_bindings.{medium}.evidence_ids")
        if any(not isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
            raise PackageSchemaError(f"medium_bindings.{medium}.source_ids must be unique strings")
        if any(not isinstance(item, str) for item in artifacts) or len(set(artifacts)) != len(artifacts):
            raise PackageSchemaError(f"medium_bindings.{medium}.artifact_paths must be unique strings")
        for item in artifacts: _relative(item, f"medium_bindings.{medium}.artifact_paths")
        if any(not isinstance(item, str) for item in evidence_ids) or len(set(evidence_ids)) != len(evidence_ids):
            raise PackageSchemaError(f"medium_bindings.{medium}.evidence_ids must be unique strings")
        if isinstance(binding["message_index"], bool) or not isinstance(binding["message_index"], int):
            raise PackageSchemaError(f"medium_bindings.{medium}.message_index must be an integer")
        receipt = binding["adapter_receipt"]
        if not isinstance(receipt, dict) or set(receipt) != {"path", "sha256"}:
            raise PackageSchemaError(f"medium_bindings.{medium}.adapter_receipt must contain path and sha256")
        _relative(receipt["path"], f"medium_bindings.{medium}.adapter_receipt.path")
        if not isinstance(receipt["sha256"], str) or not _HASH.fullmatch(receipt["sha256"]):
            raise PackageSchemaError(f"medium_bindings.{medium}.adapter_receipt.sha256 must be a SHA-256 digest")
    review = package["semantic_review"]
    if not isinstance(review, dict) or set(review) != {"campaign_hash", "reviewer", "status", "observations"}:
        raise PackageSchemaError("semantic_review must contain campaign_hash, reviewer, status, and observations")
    if not isinstance(review["campaign_hash"], str) or not _HASH.fullmatch(review["campaign_hash"]):
        raise PackageSchemaError("semantic_review.campaign_hash must be a SHA-256 digest")
    _text(review["reviewer"], "semantic_review.reviewer", maximum=160)
    if not isinstance(review["status"], str) or review["status"] not in _REVIEW:
        raise PackageSchemaError("semantic_review.status must be passed, failed, or uninspected")
    observations = _array(review["observations"], "semantic_review.observations", nonempty=False)
    if any(not isinstance(item, str) or not item.strip() for item in observations):
        raise PackageSchemaError("semantic_review.observations must contain nonempty strings")
    evidence = _array(evidence, "evidence", limit=_MAX_ITEMS * len(MEDIUMS))
    evidence_ids: set[str] = set()
    for index, item in enumerate(evidence):
        path = f"evidence[{index}]"
        if not isinstance(item, dict):
            raise PackageSchemaError(f"{path} must be an object")
        evidence_id = _text(item.get("id"), f"{path}.id", maximum=128)
        if evidence_id in evidence_ids:
            raise PackageSchemaError("evidence IDs must be unique")
        evidence_ids.add(evidence_id)
        _text(item.get("medium"), f"{path}.medium", maximum=32)
        _relative(item.get("source"), f"{path}.source"); _relative(item.get("artifact"), f"{path}.artifact")
    return package, evidence, selected_media


def _receipt_outputs(root: Path, binding: dict[str, Any]) -> dict[str, str]:
    receipt_ref = binding["adapter_receipt"]
    receipt_path = _path(root, receipt_ref["path"])
    if file_hash(receipt_path) != receipt_ref["sha256"]:
        raise ValueError("adapter receipt hash is stale")
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("adapter receipt is not valid JSON") from exc
    _json_value(receipt, "adapter receipt")
    outputs = receipt.get("artifact_hashes") if isinstance(receipt, dict) and receipt.get("status") == "passed" else None
    if not isinstance(outputs, dict) or not outputs or any(not isinstance(key, str) or not isinstance(value, str) or not _HASH.fullmatch(value) for key, value in outputs.items()):
        raise ValueError("adapter receipt has no current artifact_hashes")
    return dict(outputs)


def verify_campaign_package(project: str | os.PathLike[str], package: Any, evidence: Any, selected_media: Any) -> dict[str, Any]:
    try:
        package, evidence, selected_media = _normalize(package, evidence, selected_media)
    except (PackageSchemaError, ValueError) as exc:
        return {"status": "failed", "gaps": [f"schema: {exc}"]}
    root = Path(project).resolve(); gaps: list[str] = []; hard = False
    try:
        campaign = validate_campaign(package["campaign"])
    except Exception as exc:
        return {"status": "failed", "gaps": [f"campaign invalid: {exc}"]}
    refs: dict[str, dict[str, Any]] = {}
    for ref in package["source_refs"]:
        try:
            path = _path(root, ref["path"])
            if file_hash(path) != ref["sha256"]: raise ValueError("hash is stale")
            refs[ref["id"]] = ref
        except (OSError, ValueError) as exc:
            gaps.append(f"source_ref {ref['id']}: {exc}"); hard = True
    assets = campaign["identity"]["assets"]
    assets = assets if isinstance(assets, list) else list(assets.values())
    for asset in assets:
        if asset.get("rights") == "unknown" or not any(ref["sha256"] == asset.get("hash") and ref["rights"] == asset.get("rights") for ref in refs.values()):
            gaps.append(f"identity asset source or rights mismatch: {asset.get('id', '?')}"); hard = True
    claims = {claim["id"]: claim for claim in campaign["claims"]}; messages = campaign["messages"]
    evidence_by_id = {item["id"]: item for item in evidence}; used_evidence: set[str] = set(); bound_all: list[dict[str, Any]] = []
    for medium in selected_media:
        binding = package["medium_bindings"][medium]
        source_ids, artifacts, evidence_ids = binding["source_ids"], binding["artifact_paths"], binding["evidence_ids"]
        if any(item not in refs for item in source_ids): gaps.append(f"medium {medium} has unresolved source IDs"); hard = True
        try:
            receipt_outputs = _receipt_outputs(root, binding)
            if not set(artifacts) <= set(receipt_outputs): raise ValueError("artifact_hashes do not cover every bound artifact")
        except (OSError, ValueError) as exc:
            gaps.append(f"medium {medium} adapter receipt: {exc}"); hard = True; receipt_outputs = {}
        for artifact in artifacts:
            try:
                path = _path(root, artifact)
                if receipt_outputs.get(artifact) != file_hash(path): raise ValueError("is not in current adapter receipt")
            except (OSError, ValueError) as exc:
                gaps.append(f"medium {medium} artifact {artifact}: {exc}"); hard = True
        projection = campaign["projections"].get(medium)
        if not isinstance(projection, dict): gaps.append(f"missing selected projection: {medium}"); hard = True; projection = {"claim_ids": []}
        matching_messages = [message for message in messages if message.get("medium") == medium]
        index = binding["message_index"]
        if len(matching_messages) != 1 or not 0 <= index < len(messages) or messages[index].get("medium") != medium:
            gaps.append(f"medium {medium} must bind exactly one medium-specific message"); hard = True; message = None
        else:
            message = messages[index]
        claim_ids = projection.get("claim_ids", [])
        for claim_id in claim_ids:
            claim = claims.get(claim_id)
            if claim and claim.get("status") == "unverified": gaps.append(f"unverified claim in {medium}: {claim_id}"); hard = True
            if claim and claim.get("status") == "supported" and claim.get("source") not in source_ids: gaps.append(f"supported claim source is not bound in {medium}: {claim_id}"); hard = True
        if message is not None and not set(message.get("evidence_claim_ids", [])) <= set(claim_ids): gaps.append(f"medium {medium} message claims are not bound to projection"); hard = True
        source_paths = {refs[item]["path"] for item in source_ids if item in refs}; artifact_evidence: dict[str, list[dict[str, Any]]] = {artifact: [] for artifact in artifacts}
        for evidence_id in evidence_ids:
            if evidence_id in used_evidence: gaps.append(f"evidence is bound more than once: {evidence_id}"); hard = True; continue
            used_evidence.add(evidence_id); item = evidence_by_id.get(evidence_id)
            if item is None or item["medium"] != medium: gaps.append(f"evidence is missing or bound to another medium: {evidence_id}"); hard = True; continue
            try:
                _path(root, item["source"]); _path(root, item["artifact"])
            except (OSError, ValueError) as exc:
                gaps.append(f"evidence {evidence_id}: {exc}"); hard = True; continue
            check = verify_evidence(root, item)
            if check["status"] != "passed": gaps.extend([f"evidence {evidence_id}: {reason}" for reason in check["reasons"]]); hard = True; continue
            if item["source"] not in source_paths or item["artifact"] not in artifact_evidence:
                gaps.append(f"evidence {evidence_id} is not bound to listed source/artifact"); hard = True; continue
            artifact_evidence[item["artifact"]].append(item); bound_all.append(item)
        for artifact, items in artifact_evidence.items():
            if not items: gaps.append(f"artifact lacks current bound evidence: {artifact}"); hard = True
    if set(evidence_by_id) != used_evidence:
        gaps.append("evidence contains records outside the selected medium bindings"); hard = True
    review = package["semantic_review"]
    if review["campaign_hash"] != _hash(campaign): gaps.append("semantic_review campaign hash is stale"); hard = True
    elif review["status"] == "failed": gaps.append("semantic review failed"); hard = True
    elif review["status"] == "uninspected": gaps.append("semantic review is uninspected")
    gate = evidence_gate(root, bound_all, required={"selected_media": selected_media})
    if gate["status"] == "failed": gaps.extend(gate["reasons"]); hard = True
    elif gate["status"] == "blocked": gaps.extend(gate["unimplemented_checks"])
    return {"status": "failed" if hard else ("blocked" if gaps else "passed"), "gaps": gaps, "campaign_hash": _hash(campaign), "selected_media": list(selected_media)}
