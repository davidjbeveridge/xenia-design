#!/usr/bin/env python3
"""Lock and compare source-bound preservation evidence; never infer visual taste."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

CATEGORIES = {
    "identity_assets": {"asset", "review"},
    "palette": {"color", "review"},
    "critical_content": {"text", "review"},
    "functional_paths": {"link", "behavior", "review"},
    "interactions": {"behavior", "review"},
    "motion": {"motion", "review"},
    "domain_realism": {"review"},
}
SHA = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    def reject(value):
        raise ValueError("non-finite JSON number: " + value)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject, object_pairs_hook=unique)


def file_path(root, name):
    require(isinstance(name, str) and name and "\\" not in name, "invalid file path")
    part = Path(name)
    require(not part.is_absolute() and ".." not in part.parts, "path must be project-relative without traversal")
    root = Path(root).resolve()
    result = root / part
    probe = result
    while probe != root:
        require(not probe.is_symlink(), "symlink evidence/source is forbidden: " + name)
        probe = probe.parent
    require(result.is_file() and result.resolve().is_relative_to(root), "missing evidence/source: " + name)
    return result


def reference(root, name):
    p = file_path(root, name)
    return {"path": name, "sha256": digest(p.read_bytes())}


def read_ref(root, ref):
    require(isinstance(ref, dict) and set(ref) == {"path", "sha256"}, "invalid file reference")
    require(isinstance(ref["sha256"], str) and SHA.fullmatch(ref["sha256"]), "invalid SHA-256")
    p = file_path(root, ref["path"])
    require(digest(p.read_bytes()) == ref["sha256"], "stale or changed evidence: " + ref["path"])
    return p


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate_plan(plan):
    require(isinstance(plan, dict) and type(plan.get("schema_version")) is int and plan["schema_version"] == 1, "plan requires schema_version 1")
    coverage = plan.get("coverage")
    require(isinstance(coverage, dict) and set(coverage) == set(CATEGORIES), "inventory must cover all seven preservation categories")
    contexts = plan.get("contexts")
    require(isinstance(contexts, list) and 0 < len(contexts) <= 16, "plan needs 1-16 capture contexts")
    context_ids = set()
    for ctx in contexts:
        require(isinstance(ctx, dict) and isinstance(ctx.get("id"), str) and ID.fullmatch(ctx["id"]), "invalid context id")
        require(ctx["id"] not in context_ids, "duplicate context id")
        context_ids.add(ctx["id"])
        require(nonempty(ctx.get("route")) and ctx["route"].startswith("/") and not ctx["route"].startswith("//"), "context route must be origin-relative")
        vp = ctx.get("viewport")
        require(isinstance(vp, dict) and set(vp) == {"width", "height"} and all(type(v) is int and 100 <= v <= 4096 for v in vp.values()), "invalid viewport")
        require(ctx.get("reduced_motion") in ("reduce", "no-preference"), "reduced-motion context must be explicit")
        require(ctx.get("color_scheme") in ("light", "dark"), "color scheme must be explicit")
    items = plan.get("items")
    require(isinstance(items, list) and 0 < len(items) <= 200, "plan needs 1-200 protected items")
    ids, covered = set(), set()
    for item in items:
        require(isinstance(item, dict) and isinstance(item.get("id"), str) and ID.fullmatch(item["id"]), "invalid item id")
        require(item["id"] not in ids, "duplicate item id")
        ids.add(item["id"])
        cat = item.get("category")
        require(isinstance(cat, str) and cat in CATEGORIES, "unknown preservation category")
        covered.add(cat)
        require(nonempty(item.get("label")) and nonempty(item.get("rationale")), "each protected item needs a label and rationale")
        targets = item.get("contexts")
        require(isinstance(targets, list) and targets and all(isinstance(c, str) and c in context_ids for c in targets) and len(set(targets)) == len(targets), "invalid item contexts")
        probe = item.get("probe")
        require(isinstance(probe, dict) and isinstance(probe.get("kind"), str) and probe["kind"] in CATEGORIES[cat], "unsupported probe for category")
        kind = probe["kind"]
        require(nonempty(probe.get("selector")) and len(probe["selector"]) <= 512, "probe needs a bounded selector")
        if kind == "color":
            require(probe.get("property") in ("color", "background-color", "border-top-color", "fill", "stroke"), "unsupported color property")
        if kind == "text":
            require(nonempty(probe.get("contains")), "text probe must name the critical text, not lock incidental copy")
        if kind == "behavior":
            require(isinstance(probe.get("actions"), list) and probe["actions"], "behavior requires exercised actions")
            expect = probe.get("expect")
            require(isinstance(expect, dict) and expect.get("kind") in ("visible", "text", "url"), "behavior needs an observable outcome")
            require(nonempty(expect.get("value")), "behavior outcome needs a value")
        if kind == "motion":
            require(type(probe.get("sample_ms")) is int and 50 <= probe["sample_ms"] <= 2000, "motion sample_ms must be 50-2000")
            threshold = probe.get("min_changed_fraction")
            require(type(threshold) in (int, float) and math.isfinite(threshold) and 0 < threshold <= 1, "motion needs a positive pixel-change threshold")
        actions = probe.get("actions", [])
        require(isinstance(actions, list) and len(actions) <= 16, "too many or malformed actions")
        for action in actions:
            require(isinstance(action, dict) and action.get("type") in ("click", "hover", "press", "scroll"), "unsupported action; arbitrary scripts are forbidden")
            if action["type"] == "scroll":
                require(set(action) == {"type", "x", "y"} and all(type(action[k]) is int and abs(action[k]) <= 10000 for k in ("x", "y")), "invalid scroll action")
            else:
                require(nonempty(action.get("selector")) and len(action["selector"]) <= 512, "action needs a selector")
                keys = {"type", "selector", "key"} if action["type"] == "press" else {"type", "selector"}
                require(set(action) == keys, "unsupported action fields")
                if action["type"] == "press":
                    require(action.get("key") in ("Enter", "Escape", "Tab", "Space", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"), "unsupported key")
    for cat, state in coverage.items():
        require(isinstance(state, dict) and nonempty(state.get("notes")), "inventory needs extraction/authority notes: " + cat)
        require(state.get("status") == ("reviewed" if cat in covered else "not-applicable"), "unresolved or silently empty inventory: " + cat)
    authority = plan.get("authority_files", [])
    require(isinstance(authority, list), "authority_files must be an array")
    return plan


def validate_observation(root, ref, plan_ref, plan, phase, live=False):
    path = read_ref(root, ref)
    obs = load(path)
    require(isinstance(obs, dict) and type(obs.get("schema_version")) is int and obs["schema_version"] == 1, "invalid observation schema")
    require(obs.get("kind") == "xenia-preservation-observation" and obs.get("phase") == phase, "wrong observation kind/phase")
    require(obs.get("plan_sha256") == plan_ref["sha256"], "observation used a different protection plan")
    require(obs.get("contexts") == plan["contexts"], "capture contexts differ from locked baseline")
    sources, archives = obs.get("sources"), obs.get("source_archives")
    require(isinstance(sources, dict) and sources and isinstance(archives, dict) and set(sources) == set(archives), "observation needs archived source bindings")
    for name, sha in sources.items():
        require(isinstance(name, str) and isinstance(sha, str) and SHA.fullmatch(sha), "invalid source binding")
        archive = read_ref(root, archives[name])
        require(digest(archive.read_bytes()) == sha, "source archive does not match captured source")
        if live:
            require(digest(file_path(root, name).read_bytes()) == sha, "candidate evidence is stale for source: " + name)
    evidence = obs.get("evidence")
    require(isinstance(evidence, dict) and evidence, "observation needs actual evidence files")
    for key, entry in evidence.items():
        require(isinstance(key, str) and isinstance(entry, dict) and entry.get("kind") in ("render", "frame", "test", "playback", "listening"), "invalid evidence kind")
        read_ref(root, entry.get("file"))
    rows = obs.get("items")
    require(isinstance(rows, list), "observation items must be an array")
    by_key = {}
    expected = {(item["id"], c) for item in plan["items"] for c in item["contexts"]}
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("context"), str), "invalid observation item")
        key = (row["id"], row["context"])
        require(key in expected and key not in by_key, "unknown or duplicate observation item")
        require(type(row.get("present")) is bool and isinstance(row.get("value"), dict), "malformed observed presence/value")
        refs = row.get("evidence")
        require(isinstance(refs, list) and refs and all(isinstance(r, str) and r in evidence for r in refs), "item lacks bound evidence")
        require(any(evidence[r]["kind"] == "render" for r in refs), "item needs rendered integration evidence")
        by_key[key] = row
    require(set(by_key) == expected, "protected items or capture contexts disappeared from observations")
    return obs, by_key


def changed_fraction(root, evidence, ids):
    # Pixel differences establish activity, not that the motion is aesthetically right.
    from PIL import Image, ImageChops
    frames = []
    for key in ids:
        require(isinstance(key, str) and key in evidence and evidence[key]["kind"] == "frame", "motion needs bound frame evidence")
        with Image.open(read_ref(root, evidence[key]["file"])) as image:
            require(image.width * image.height <= 16_000_000, "motion frame exceeds pixel budget")
            frames.append(image.convert("RGB"))
    require(len(frames) >= 3, "motion needs at least three observed frames")
    require(len({im.size for im in frames}) == 1, "motion frame dimensions changed within capture")
    result = 0.0
    for a, b in zip(frames, frames[1:]):
        diff = ImageChops.difference(a, b)
        channels = diff.split()
        maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
        histogram = maximum.histogram()
        result = max(result, sum(histogram[9:]) / (a.width * a.height))
    return result


def item_failure(root, item, row, evidence):
    if row["present"] is not True:
        return "protected target is absent, hidden, unloaded, or could not be exercised"
    value, probe = row["value"], item["probe"]
    kind = probe["kind"]
    if kind == "asset":
        return None if isinstance(value.get("sha256"), str) and SHA.fullmatch(value["sha256"]) and value.get("loaded") is True else "identity asset was not loaded and fingerprinted"
    if kind == "color":
        return None if nonempty(value.get("color")) else "protected palette role has no observed color"
    if kind == "text":
        return None if nonempty(value.get("text")) and " ".join(probe["contains"].split()) in " ".join(value["text"].split()) else "critical text disappeared"
    if kind == "link":
        return None if nonempty(value.get("destination")) else "functional destination disappeared"
    if kind == "behavior":
        return None if value.get("passed") is True and value.get("exercised") is True else "functional/interaction outcome did not pass"
    if kind == "motion":
        ids = value.get("frames")
        require(isinstance(ids, list) and 3 <= len(ids) <= 8, "invalid motion frame inventory")
        return None if changed_fraction(root, evidence, ids) >= probe["min_changed_fraction"] else "protected motion stopped or is unobservable"
    return None  # Semantic review is separately required below; never inferred here.


def verify_run(record, root, require_preservation=False):
    errors = []
    try:
        w = record.get("workflow", {}) if isinstance(record, dict) else {}
        require(isinstance(w, dict), "workflow must be an object")
        required = require_preservation or w.get("revision_skill") == "xenia-make-it-pop" or "preservation" in w
        if not required:
            return {"status": "NOT_REQUIRED", "errors": [], "checked": 0}
        binding = w.get("preservation")
        require(isinstance(binding, dict), "Make It Pop requires a locked preservation inventory before design")
        plan_ref, before_ref, after_ref = (binding.get(k) for k in ("plan", "baseline", "candidate"))
        plan = validate_plan(load(read_ref(root, plan_ref)))
        for authority in plan.get("authority_files", []):
            read_ref(root, authority)
        before, old = validate_observation(root, before_ref, plan_ref, plan, "baseline")
        after, new = validate_observation(root, after_ref, plan_ref, plan, "candidate", live=True)
        # Final workflow evidence must refer to exactly the same source revision.
        if w.get("artifact_sources"):
            supplied = {r["path"]: r["sha256"] for r in w["artifact_sources"]}
            require(supplied == after["sources"], "preservation evidence is not bound to workflow artifact_sources")
        review = load(read_ref(root, binding["review"])) if binding.get("review") else None
        review_rows = {}
        if review is not None:
            require(isinstance(review, dict) and review.get("baseline") == before_ref and review.get("candidate") == after_ref and review.get("plan") == plan_ref, "review is stale or bound to different evidence")
            require(isinstance(review.get("items"), list), "review needs item-specific findings")
            for entry in review["items"]:
                require(isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("context"), str), "invalid review item")
                key = (entry["id"], entry["context"])
                require(key in old and key not in review_rows, "unknown or duplicate review item")
                require(nonempty(entry.get("reviewer")) and nonempty(entry.get("finding")), "review must identify inspector and actual finding")
                require(entry.get("status") in ("preserved", "regressed", "unverified"), "invalid review status")
                review_rows[key] = entry
        for item in plan["items"]:
            for ctx in item["contexts"]:
                key = (item["id"], ctx)
                for phase, row, obs in (("baseline", old[key], before), ("candidate", new[key], after)):
                    issue = item_failure(root, item, row, obs["evidence"])
                    if issue:
                        errors.append(f"{item['id']} [{ctx}/{phase}]: {issue}")
                kind = item["probe"]["kind"]
                field = {"asset": "sha256", "color": "color", "link": "destination"}.get(kind)
                if field and old[key]["value"].get(field) != new[key]["value"].get(field):
                    errors.append(f"{item['id']} [{ctx}]: protected {field} changed")
                # Identity/palette need a whole-composition inspection even when
                # asset bytes/token values survive in an irrelevant hidden corner.
                needs_review = kind == "review" or item["category"] in ("identity_assets", "palette", "motion")
                entry = review_rows.get(key)
                if needs_review and (not entry or entry["status"] != "preserved"):
                    errors.append(f"{item['id']} [{ctx}]: item-specific pre/post inspection is missing, unverified, or regressed")
                elif entry and entry["status"] != "preserved":
                    errors.append(f"{item['id']} [{ctx}]: reviewer reported {entry['status']}")
        return {"status": "FAIL" if errors else "PASS", "errors": errors, "checked": len(old),
                "limitations": ["Pixel activity is not choreography or domain-realism proof.", "Review findings are source-bound attestations, not independently authenticated perception."]}
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        return {"status": "FAIL", "errors": [str(exc)], "checked": 0}


def write_json(path, data, exclusive=False):
    path = Path(path)
    require(not path.is_symlink(), "output may not be a symlink")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if exclusive:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
    else:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".preservation-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(text)
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate-plan", "lock", "attach", "verify"))
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--run")
    parser.add_argument("--plan")
    parser.add_argument("--baseline")
    parser.add_argument("--candidate")
    parser.add_argument("--review")
    parser.add_argument("--out")
    args = parser.parse_args()
    try:
        root = args.project.resolve()
        if args.command == "validate-plan":
            validate_plan(load(file_path(root, args.plan)))
            print('{"valid": true}')
            return 0
        run_path = file_path(root, args.run)
        record = load(run_path)
        require(isinstance(record.get("workflow"), dict), "initialize the existing Xenia run first")
        w = record["workflow"]
        if args.command == "lock":
            require("preservation" not in w, "baseline already locked; re-entry must not replace it")
            plan_ref = reference(root, args.plan)
            plan = validate_plan(load(read_ref(root, plan_ref)))
            for authority in plan.get("authority_files", []):
                read_ref(root, authority)
            before_ref = reference(root, args.baseline)
            before, rows = validate_observation(root, before_ref, plan_ref, plan, "baseline", live=True)
            for item in plan["items"]:
                for ctx in item["contexts"]:
                    issue = item_failure(root, item, rows[(item["id"], ctx)], before["evidence"])
                    require(not issue, f"cannot protect missing/unverified baseline {item['id']}: {issue}")
            w["revision_skill"] = "xenia-make-it-pop"
            w["preservation"] = {"plan": plan_ref, "baseline": before_ref, "candidate": None, "review": None}
            write_json(run_path, record)
            print('{"locked": true, "verification": "pending"}')
            return 0
        if args.command == "attach":
            require(isinstance(w.get("preservation"), dict), "lock a baseline first")
            binding = w["preservation"]
            read_ref(root, binding["plan"])
            read_ref(root, binding["baseline"])
            binding["candidate"] = reference(root, args.candidate)
            binding["review"] = reference(root, args.review) if args.review else None
            write_json(run_path, record)
        result = verify_run(record, root, require_preservation=True)
        if args.out:
            target = Path(args.out)
            require(not target.is_absolute() and ".." not in target.parts and "\\" not in args.out, "unsafe report path")
            probe = root / target
            while probe != root:
                require(not probe.is_symlink(), "report may not traverse symlinks")
                probe = probe.parent
            require((root / target).resolve() != run_path.resolve(), "report may not overwrite run")
            write_json(root / target, result, exclusive=True)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "PASS" else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "FAIL", "errors": [str(exc)]}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
