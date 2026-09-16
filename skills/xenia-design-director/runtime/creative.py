"""Bounded authored mechanism search and transform request primitives."""
from __future__ import annotations
import copy, hashlib, json
from pathlib import Path
from typing import Any, Mapping
from .search import sample_candidates, choose_maximin, build_reference_index, lexical_retrieve
from .contracts import validate
MEDIA={"web","slides","documents","images","video","audio"}
OPS={"reorder-sequence","group-to-network","persistent-object","scale-inversion","foreground-background"}
AXES={"topology","temporal_structure","focal_hierarchy","interaction","representation"}
CAPS={m:set(OPS) for m in MEDIA}
CAPS["images"]={"group-to-network","scale-inversion","foreground-background"}
CAPS["documents"]={"reorder-sequence","group-to-network","foreground-background"}
CAPS["audio"]={"reorder-sequence","persistent-object","foreground-background"}
def _hash(v): return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
def load_corpus(path: str|Path) -> list[dict[str,Any]]:
    data=json.loads(Path(path).read_text())
    if type(data.get("schema_version")) is not int or data.get("schema_version")!=1 or data.get("kind")!="authored-mechanism-corpus": raise ValueError("invalid mechanism corpus")
    rows=data.get("entries")
    if not isinstance(rows,list) or len(rows)!=18: raise ValueError("corpus must contain 18 mechanisms")
    seen=set()
    for row in rows:
        if not isinstance(row,dict) or row.get("kind")!="authored-mechanism" or row.get("rights")!="owned": raise ValueError("corpus entry must be owned authored mechanism")
        if row.get("id") in seen: raise ValueError("duplicate mechanism id")
        seen.add(row.get("id"))
        if row.get("medium") not in MEDIA or row.get("source") != "runtime/assets/mechanisms.json": raise ValueError("invalid corpus medium/source")
    if {r["medium"] for r in rows} != MEDIA: raise ValueError("corpus must cover all media")
    return rows

def retrieve_mechanisms(query: str, *, medium: str, limit: int = 6, corpus_path: str|Path|None = None) -> list[dict[str,Any]]:
    """Retrieve owned recipe references; this does not supply visual exemplars."""
    if not isinstance(query,str) or not query.strip() or medium not in MEDIA:
        raise ValueError("query and supported medium required")
    if type(limit) is not int or not 1 <= limit <= 6: raise ValueError("reference limit must be from 1 to 6")
    rows=load_corpus(corpus_path or Path(__file__).with_name("assets")/"mechanisms.json")
    by_id={row["id"]:row for row in rows if row["medium"]==medium}
    index=build_reference_index([{**row,"tags":list(row.get("axes",{}).values())} for row in by_id.values()])
    selected=lexical_retrieve(index,query,limit=limit,production_only=True)
    return [{**copy.deepcopy(by_id[row.id]),"reference_kind":"authored recipe; not a visual exemplar",
             "reference_hash":_hash(by_id[row.id])} for row in selected]
def creative_search(axes: Mapping[str,list[str]], *, seed: int, media: str, count: int=64, protected: list[str]=()) -> dict[str,Any]:
    if media not in MEDIA or not isinstance(seed,int) or isinstance(seed,bool) or not 0<=seed<2**64: raise ValueError("invalid media or seed")
    if type(count) is not int or not 1 <= count <= 64: raise ValueError("candidate count must be an integer from 1 to 64")
    if any(k not in AXES for k in axes): raise ValueError("unknown candidate axis")
    total=1
    for values in axes.values(): total*=len(values)
    pool=sample_candidates(axes,seed=seed,count=min(count,64,total)); selected=choose_maximin(pool,count=min(6,len(pool)))
    return {"schema_version":1,"media":media,"seed":seed,"pool":pool,"selected":selected,"render_requests":selected[:3],"production_allowed":False,"protected":sorted(protected),"lineage":[{"candidate":x,"parent_hash":None,"seed":seed} for x in selected]}
def transform_request(parent: Mapping[str,Any], *, operation: str, seed: int, changed_axes: list[str], protected_strengths: list[str], medium: str, intent: Mapping[str,Any]|None=None) -> dict[str,Any]:
    if medium not in MEDIA or operation not in CAPS[medium]: raise ValueError("unsupported transform for medium")
    if not isinstance(seed,int) or isinstance(seed,bool) or not 0<=seed<2**64 or not changed_axes or any(x not in AXES for x in changed_axes): raise ValueError("invalid seed or changed axes")
    if not isinstance(parent,Mapping) or any(axis not in parent for axis in changed_axes): raise ValueError("changed axes must exist in parent")
    if len(set(changed_axes)) != len(changed_axes): raise ValueError("changed axes must be unique")
    if not isinstance(protected_strengths,list) or any(not isinstance(item,str) or not item for item in protected_strengths): raise ValueError("protected strengths must be nonempty strings")
    if set(changed_axes) & set(protected_strengths): raise ValueError("protected axes cannot be changed")
    if operation in (intent or {}).get("representation_constraints",{}).get("forbidden_shortcuts",[]): raise ValueError("operation forbidden by intent")
    return {"schema_version":1,"kind":"treatment-request","operation":operation,"medium":medium,"parent_hash":_hash(parent),"seed":seed,"changed_axes":list(changed_axes),"protected_strengths":copy.deepcopy(protected_strengths),"request":{"status":"render-request","source_values":{axis:copy.deepcopy(parent[axis]) for axis in changed_axes},"protected_verification":"pending rendered inspection","aesthetic_claims":[]},"production_allowed":False}
def treatment_requests(search: Mapping[str,Any], *, operation: str, medium: str, protected_strengths: list[str], intent: Mapping[str,Any]|None=None) -> list[dict[str,Any]]:
    return [transform_request(c,operation=operation,seed=search["seed"],changed_axes=list(c),protected_strengths=protected_strengths,medium=medium,intent=intent) for c in search.get("render_requests",[])[:3]]
def stop_reason(critic: Mapping[str,Any], *, round: int) -> str:
    """Return a bounded reason from an explicit, hash-bound Critic record.

    Legacy arbitrary score/mapping payloads are intentionally rejected; callers
    may preserve them through ``contracts.migrate_legacy`` without treating
    them as inspection evidence.
    """
    validate("Critic", dict(critic))
    if round >= 2 or critic.get("decision") == "stop": return "maximum mutation rounds reached" if round >= 2 else "critic requested stop"
    if critic.get("decision") == "revise": return "critic found a measured gap requiring revision"
    return "continue only with a concrete measured gap"
