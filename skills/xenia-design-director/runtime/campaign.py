"""Deterministic identity and campaign messaging contracts.

Lexical checks here do not certify truth, taste, or semantic quality; those remain
explicit human-review requirements.
"""
from __future__ import annotations
import copy, hashlib, json, re, math
from typing import Any, Mapping

SCHEMA_VERSION = 1
CLAIM_STATUSES = {"supported", "synthetic", "unverified"}
MEDIUMS = {"web", "slides", "documents", "images", "video", "audio"}

def _json(v: Any) -> None:
    if isinstance(v,float) and not math.isfinite(v): raise ValueError("JSON numbers must be finite")
    if v is None or isinstance(v, (str, bool, int, float)): return
    if isinstance(v, list):
        for x in v: _json(x)
        return
    if isinstance(v, dict):
        if not all(isinstance(k, str) for k in v): raise ValueError("object keys must be strings")
        for x in v.values(): _json(x)
        return
    raise ValueError("invalid JSON value")

def _text(v: Any, field: str) -> None:
    if not isinstance(v, str) or not v.strip(): raise ValueError(f"{field} must be non-empty")

def identity_hash(identity: Mapping[str, Any]) -> str:
    value = {k: identity[k] for k in identity if k not in {"identity_hash", "schema_version"}}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

def validate_campaign(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict): raise ValueError("campaign must be an object")
    _json(data)
    if type(data.get("schema_version")) is not int or data.get("schema_version") != SCHEMA_VERSION: raise ValueError("schema_version must be integer 1")
    identity = data.get("identity")
    if not isinstance(identity, dict): raise ValueError("identity must be an object")
    _text(identity.get("name"), "identity.name")
    for key in ("colors", "type", "assets"):
        if not isinstance(identity.get(key), (dict, list)): raise ValueError(f"identity.{key} must be an object or array")
    for asset in identity["assets"] if isinstance(identity["assets"], list) else identity["assets"].values():
        if not isinstance(asset, dict): raise ValueError("identity assets must be objects")
        for key in ("id", "hash", "rights"): _text(asset.get(key), f"identity.asset.{key}")
        if not re.fullmatch(r"[a-fA-F0-9]{64}",asset["hash"]): raise ValueError("asset hash must be SHA256")
        if asset["rights"] not in {"owned","licensed","unknown"}: raise ValueError("invalid asset rights")
    expected = identity_hash(identity)
    if identity.get("identity_hash") not in (None, expected): raise ValueError("mismatched brand identity hash")
    claims = data.get("claims")
    if not isinstance(claims, list): raise ValueError("claims must be an array")
    claim_ids = set()
    for claim in claims:
        if not isinstance(claim, dict): raise ValueError("claim must be an object")
        for key in ("id", "text", "source", "status"): _text(claim.get(key), f"claim.{key}")
        if claim["id"] in claim_ids: raise ValueError("duplicate claim id")
        claim_ids.add(claim["id"])
        if claim["status"] not in CLAIM_STATUSES: raise ValueError("invalid claim status")
    messages = data.get("messages")
    if not isinstance(messages, list): raise ValueError("messages must be an array")
    for message in messages:
        if not isinstance(message, dict): raise ValueError("message must be an object")
        for key in ("audience", "tension", "outcome", "mechanism", "cta"): _text(message.get(key), f"message.{key}")
        if not isinstance(message.get("evidence_claim_ids"), list): raise ValueError("message.evidence_claim_ids must be an array")
        if not set(message["evidence_claim_ids"]) <= claim_ids: raise ValueError("message references unknown claim")
        if message.get("app_chrome") is True: raise ValueError("marketing messages cannot occupy app chrome slots")
        if message.get("alternate_audience") and message.get("baseline_constraints") != data.get("constraints", []): raise ValueError("alternate audience rewrite must preserve baseline constraints")
        synthetic = any(next(c for c in claims if c["id"] == cid)["status"] == "synthetic" for cid in message["evidence_claim_ids"])
        if synthetic and message.get("synthetic_disclosure") is not True: raise ValueError("synthetic claim requires disclosure")
    projections = data.get("projections")
    if not isinstance(projections, dict): raise ValueError("projections must be an object")
    for medium, projection in projections.items():
        if medium not in MEDIUMS: raise ValueError("unsupported projection medium")
        if not isinstance(projection, dict) or projection.get("identity_hash") != expected: raise ValueError("projection identity hash mismatch")
        if not set(projection.get("claim_ids", [])) <= claim_ids: raise ValueError("projection references unknown claim")
    return data

def create_campaign(identity: Mapping[str, Any], claims: list[Mapping[str, Any]], messages: list[Mapping[str, Any]], projections: Mapping[str, Any], *, constraints: list[str] | None = None, unknown: Mapping[str, Any] | None = None) -> dict[str, Any]:
    result = {"schema_version": 1, "identity": copy.deepcopy(dict(identity)), "claims": copy.deepcopy(claims), "messages": copy.deepcopy(messages), "projections": copy.deepcopy(dict(projections)), "constraints": copy.deepcopy(constraints or [])}
    if unknown: result.update(copy.deepcopy(dict(unknown)))
    result["identity"]["identity_hash"] = identity_hash(result["identity"])
    for projection in result["projections"].values():
        if isinstance(projection, dict): projection["identity_hash"] = identity_hash(result["identity"])
    validate_campaign(result)
    return result

def project_campaign(campaign: Mapping[str, Any], medium: str) -> dict[str, Any]:
    validate_campaign(dict(campaign))
    if medium not in campaign["projections"]: raise ValueError("medium projection is missing")
    return {"identity": copy.deepcopy(campaign["identity"]), "claims": [copy.deepcopy(c) for c in campaign["claims"] if c["id"] in campaign["projections"][medium]["claim_ids"]], "message": next((copy.deepcopy(m) for m in campaign["messages"] if m.get("medium") == medium), None), "projection": copy.deepcopy(campaign["projections"][medium])}

def check_package(campaign: Mapping[str, Any], *, semantic_review: bool = False) -> dict[str, Any]:
    issues=[]
    try: validate_campaign(dict(campaign))
    except ValueError as exc: issues.append(str(exc))
    claims=campaign.get("claims", []) if isinstance(campaign, Mapping) else []
    texts=[c.get("text", "").strip().lower() for c in claims if isinstance(c, Mapping)]
    if len(texts)!=len(set(texts)): issues.append("repeated identical claims")
    for claim in claims:
        if isinstance(claim, Mapping) and claim.get("status") == "unverified": issues.append(f"unverified claim: {claim.get('id','?')}")
        if isinstance(claim, Mapping) and claim.get("status") == "supported" and not claim.get("source"): issues.append(f"missing citation: {claim.get('id','?')}")
    return {"status": "failed" if issues else ("passed" if semantic_review is True else "blocked"), "issues": issues, "semantic_checks": [] if semantic_review is True else ["human semantic review required"], "semantic_review": "passed" if semantic_review is True and not issues else "blocked"}
