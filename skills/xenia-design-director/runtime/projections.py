"""Deterministic, data preserving projections for visual renderers.

The canonical model owns facts.  Topology, theme, and scenario are deliberately
small overlay languages; none can add or rewrite canonical facts.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections.abc import Mapping
from typing import Any


class ProjectionError(ValueError):
    pass


def _hash(value: Any) -> str:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    except (TypeError, ValueError) as exc:
        raise ProjectionError(f"value is not finite JSON: {exc}") from exc
    return hashlib.sha256(encoded).hexdigest()


def _obj(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ProjectionError(f"{name} must be an object")
    return dict(value)


def _ids(items: Any, name: str) -> list[str]:
    if not isinstance(items, list) or any(not isinstance(x, str) or not x for x in items):
        raise ProjectionError(f"{name} must be a list of nonempty IDs")
    if len(set(items)) != len(items):
        raise ProjectionError(f"{name} contains duplicate IDs")
    return list(items)


def validate_canonical(data: Mapping[str, Any]) -> dict[str, Any]:
    value = _obj(data, "canonical")
    try:
        json.dumps(value, allow_nan=False, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ProjectionError(f"canonical must be finite JSON: {exc}") from exc
    required = {"entities", "edges", "claims"}
    if set(value) - required:
        raise ProjectionError("canonical has unknown fields")
    if not all(isinstance(value.get(k), list) for k in required):
        raise ProjectionError("canonical requires entities, edges, and claims arrays")
    seen: set[str] = set()
    entities: list[dict[str, Any]] = []
    for entity in value["entities"]:
        item = _obj(entity, "entity")
        if set(item) - {"id", "type", "label", "data"}:
            raise ProjectionError("entity contains unknown fields")
        eid = item.get("id")
        if not isinstance(eid, str) or not eid or eid in seen:
            raise ProjectionError("entity IDs must be unique nonempty strings")
        if not isinstance(item.get("type"), str) or not item["type"] or not isinstance(item.get("label"), str):
            raise ProjectionError("entity requires type and label strings")
        if "data" in item and not isinstance(item["data"], Mapping):
            raise ProjectionError("entity data must be an object")
        seen.add(eid)
        entities.append(copy.deepcopy(item))
    edge_ids: set[str] = set()
    edges: list[dict[str, Any]] = []
    for edge in value["edges"]:
        item = _obj(edge, "edge")
        if set(item) - {"id", "source", "target", "type", "label", "data"}:
            raise ProjectionError("edge contains unknown fields")
        eid = item.get("id")
        if not isinstance(eid, str) or not eid or eid in seen or eid in edge_ids:
            raise ProjectionError("edge IDs must be unique and distinct")
        if item.get("source") not in seen or item.get("target") not in seen:
            raise ProjectionError("edge references unknown entity")
        if not isinstance(item.get("type"), str) or not item["type"]:
            raise ProjectionError("edge requires a type")
        edge_ids.add(eid)
        edges.append(copy.deepcopy(item))
    claim_ids: set[str] = set()
    claims: list[dict[str, Any]] = []
    for claim in value["claims"]:
        item = _obj(claim, "claim")
        if set(item) - {"id", "text", "status", "source", "data"}:
            raise ProjectionError("claim contains unknown fields")
        cid = item.get("id")
        if not isinstance(cid, str) or not cid or cid in seen or cid in edge_ids or cid in claim_ids:
            raise ProjectionError("claim IDs must be unique and distinct")
        if not isinstance(item.get("text"), str) or not item["text"] or item.get("status") not in {"verified", "unverified"}:
            raise ProjectionError("claim requires text and verified status")
        if not isinstance(item.get("source"), str) or not item["source"]:
            raise ProjectionError("claim requires a source")
        claim_ids.add(cid)
        claims.append(copy.deepcopy(item))
    return {"entities": entities, "edges": edges, "claims": claims}


def validate_topology(topology: Mapping[str, Any], canonical: Mapping[str, Any]) -> dict[str, Any]:
    value = _obj(topology, "topology")
    if set(value) - {"name", "positions", "groups"}:
        raise ProjectionError("topology may contain only name, positions, and groups")
    if not isinstance(value.get("name"), str) or not value["name"]:
        raise ProjectionError("topology requires a name")
    ids = {x["id"] for x in canonical["entities"]}
    positions = value.get("positions", {})
    if not isinstance(positions, Mapping):
        raise ProjectionError("topology positions must be an object")
    for eid, pos in positions.items():
        if eid not in ids:
            raise ProjectionError("topology references unknown entity")
        p = _obj(pos, "position")
        if set(p) - {"x", "y"} or any(isinstance(p.get(k), bool) or not isinstance(p.get(k), (int, float)) or not math.isfinite(p[k]) for k in ("x", "y")):
            raise ProjectionError("positions require finite x and y only")
    groups = value.get("groups", {})
    if not isinstance(groups, Mapping):
        raise ProjectionError("topology groups must be an object")
    for group, members in groups.items():
        if not isinstance(group, str) or not group:
            raise ProjectionError("group names must be nonempty strings")
        if not isinstance(members, list):
            raise ProjectionError(f"group {group} members must be an ID list")
        for eid in _ids(list(members), f"group {group}"):
            if eid not in ids:
                raise ProjectionError("topology group references unknown entity")
    return copy.deepcopy(value)


def validate_theme(theme: Mapping[str, Any]) -> dict[str, Any]:
    value = _obj(theme, "theme")
    if set(value) - {"name", "colors", "type"}:
        raise ProjectionError("theme may contain only name, colors, and type")
    if not isinstance(value.get("name"), str) or not value["name"] or "colors" not in value or "type" not in value or not isinstance(value["colors"], Mapping) or not isinstance(value["type"], Mapping):
        raise ProjectionError("theme requires name, colors, and type objects")
    if any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in value["colors"].items()):
        raise ProjectionError("theme colors must be string values")
    if any(not isinstance(k, str) or not isinstance(v, str) or not v for k, v in value["type"].items()):
        raise ProjectionError("theme type values must be strings")
    return copy.deepcopy(value)


def validate_scenario(scenario: Mapping[str, Any], canonical: Mapping[str, Any], *, production: bool = False) -> dict[str, Any]:
    value = _obj(scenario, "scenario")
    if not isinstance(production, bool):
        raise ProjectionError("production must be boolean")
    if set(value) - {"name", "entity_ids", "edge_ids", "claim_ids", "state", "values"}:
        raise ProjectionError("scenario contains unknown fields")
    if not isinstance(value.get("name"), str) or not value["name"]:
        raise ProjectionError("scenario requires a name")
    entities = {x["id"] for x in canonical["entities"]}; edges = {x["id"] for x in canonical["edges"]}; claims = {x["id"] for x in canonical["claims"]}
    for key, allowed in (("entity_ids", entities), ("edge_ids", edges), ("claim_ids", claims)):
        ids = _ids(value.get(key, []), key)
        if not set(ids) <= allowed:
            raise ProjectionError(f"{key} references unknown ID")
    if "state" in value and not isinstance(value["state"], str):
        raise ProjectionError("scenario state must be a string")
    vals = value.get("values", {})
    if not isinstance(vals, Mapping):
        raise ProjectionError("scenario values must be an object")
    canonical_claims = {x["id"]: x for x in canonical["claims"]}
    for cid, bound in vals.items():
        claim = canonical_claims.get(cid)
        expected = {"source": claim["source"], "data": copy.deepcopy(claim.get("data", {}))} if claim else None
        if cid not in claims or cid not in set(value.get("claim_ids", [])) or not isinstance(bound, Mapping) or set(bound) != {"source", "data"} or bound != expected:
            raise ProjectionError("scenario values must exactly copy the canonical claim source and data")
    if production:
        unverified = {x["id"] for x in canonical["claims"] if x["status"] != "verified"}
        if unverified & set(value.get("claim_ids", [])):
            raise ProjectionError("production projection cannot include unverified claims")
    return copy.deepcopy(value)


def build_projection(canonical: Mapping[str, Any], topology: Mapping[str, Any], theme: Mapping[str, Any], scenario: Mapping[str, Any], *, production: bool = False) -> dict[str, Any]:
    data = validate_canonical(canonical)
    topo = validate_topology(topology, data)
    sty = validate_theme(theme)
    scen = validate_scenario(scenario, data, production=production)
    selected_entities = set(scen.get("entity_ids", [])); selected_edges = set(scen.get("edge_ids", [])); selected_claims = set(scen.get("claim_ids", []))
    edge_by_id = {x["id"]: x for x in data["edges"]}
    if any(edge_by_id[eid]["source"] not in selected_entities or edge_by_id[eid]["target"] not in selected_entities for eid in selected_edges):
        raise ProjectionError("visible edges must connect selected entities")
    visible = {"entities": [x for x in data["entities"] if x["id"] in selected_entities], "edges": [x for x in data["edges"] if x["id"] in selected_edges], "claims": [x for x in data["claims"] if x["id"] in selected_claims]}
    return {"canonical_data_hash": _hash(data), "topology_hash": _hash(topo), "theme_hash": _hash(sty), "scenario_hash": _hash(scen), "topology": topo, "theme": sty, "scenario": scen, "visible": visible}


project = build_projection
canonical_hash = _hash
validate_projection = build_projection
