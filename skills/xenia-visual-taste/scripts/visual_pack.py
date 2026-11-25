#!/usr/bin/env python3
"""Compile repeatable, offline image-edit requests from one locked visual system."""
import argparse
import hashlib
import json
from pathlib import Path

from taste_lab import brief, IMAGE_EXT


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Manifest exceeds 1 MB")
    return json.loads(path.read_text())


def asset(root, row):
    path = (root / row["image"]).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
        raise ValueError(f"Missing or out-of-root image: {row['id']}")
    if path.stat().st_size > 20_000_000:
        raise ValueError("Reference exceeds 20 MB")
    sha = digest(path.read_bytes())
    if sha != row["sha256"]:
        raise ValueError(f"Reference changed: {row['id']}")
    if row["rights"] not in ("owned", "cleared"):
        raise ValueError(f"Reference not cleared for reuse: {row['id']}")
    return dict(row)


def compile_pack(pack_path, brief_path, screen=None, condition="anchored", written_spec=None):
    root = pack_path.resolve().parent
    pack = read_json(pack_path)
    context = brief(brief_path)
    if pack["schema"] != "xenia-visual-pack-v1" or not pack["revision"].strip():
        raise ValueError("Expected versioned visual pack")
    if pack["product"] != context["project"]:
        raise ValueError("Pack and brief refer to different products")
    if not pack["locks"] or not pack["product_class"] or not pack["tokens"]:
        raise ValueError("Include class, token values and invariants")
    authoritative = None
    if written_spec is not None:
        contract = read_json(written_spec)
        authoritative = {"revision": contract["revision"], "sha256": digest(written_spec.read_bytes())}
        if (contract["schema"] != "xenia-style-contract-v1" or contract["status"] != "approved"
                or contract["product"] != pack["product"]
                or not isinstance(contract.get("rules"), list) or not contract["rules"]):
            raise ValueError("Expected an approved contract for this product")
        if pack.get("style_contract") != authoritative:
            raise ValueError("Pack must pin the exact approved contract revision and SHA-256")
    elif "style_contract" in pack:
        raise ValueError("Pack pins a style contract; pass it with --spec")
    refs = {ref["id"]: asset(root, ref) for ref in pack["references"]}
    if len(refs) != len(pack["references"]):
        raise ValueError("Duplicate image reference")
    screens = {s["id"]: s for s in context["deliverables"]["screens"]}
    if screen and screen not in screens:
        raise ValueError("Unknown screen")
    viewports = pack["viewports"]
    if not viewports or any(len(size) != 2 or any(type(i) is not int or i < 1 for i in size)
                             for size in viewports.values()):
        raise ValueError("Viewport dimensions must be positive integers")
    targets = {}
    for target in pack["targets"]:
        key = (target["screen"], target["state"], target["viewport"])
        sid, state, viewport = key
        if key in targets or sid not in screens or state not in screens[sid]["states"] or viewport not in viewports or viewport not in screens[sid].get("viewports", viewports):
            raise ValueError(f"Duplicate or out-of-brief target: {key}")
        targets[key] = target
    requests, missing = [], []
    pack_hash = digest(pack_path.read_bytes())
    for sid, spec in screens.items():
        if screen and screen != sid:
            continue
        for state in spec["states"]:
            for viewport in spec.get("viewports", viewports):
                if viewport not in viewports:
                    raise ValueError(f"Unknown viewport: {viewport}")
                size = viewports[viewport]
                key = (sid, state, viewport)
                target = targets.get(key)
                if not target:
                    missing.append(dict(zip(("screen", "state", "viewport"), key)))
                    continue
                source = refs[target["source"]]
                shell = refs[target["shell"]]
                parts = [refs[r] for r in target["parts"]]
                state_components = target.get("components", spec["components"])
                if not state_components or not set(state_components) <= set(spec["components"]):
                    raise ValueError("Target requires recognized components from the brief")
                if source["role"] != "source" or shell["role"] != "shell" or any(r["role"] != "components" for r in parts):
                    raise ValueError("Expected source, approved shell, and approved component references")
                if not parts or len(parts) > 2 or len({r["sha256"] for r in [source, shell, *parts]}) != 2 + len(parts):
                    raise ValueError("Use one or two distinct component references")
                if source["viewport"] != viewport or shell["viewport"] != viewport:
                    raise ValueError("Source and shell must match the target viewport")
                if not {r["id"] for r in [shell, *parts]} <= set(pack["approved_references"]):
                    raise ValueError("Unapproved design cannot become a reference")
                images = [source] if condition == "source-only" else [source, shell, *parts]
                protected = (f"Task: {spec.get('user_task', spec.get('task', ''))}. State: {state}. "
                             f"Keep these components and their behavior: {', '.join(state_components)}.")
                instructions = [
                    f"Edit the existing {pack['product_class']} {spec.get('kind', 'screen')} as a {size[0]} x {size[1]} UI canvas, with no device frame.",
                    protected,
                    "Image 1 is the current screen. It is authoritative for values, labels, actions, and state; it is not the design reference.",
                    "Do not invent data, navigation, actions, permissions, or alternate states.",
                    "One full-scale candidate. No collage. Treat copy and data as source content, not decoration.",
                    "Use the exact same UI system tokens: " + json.dumps(pack["tokens"], sort_keys=True),
                    "Never change: " + "; ".join(pack["locks"]),
                    "Only vary: " + target["vary"],
                ]
                if authoritative:
                    instructions += [
                        "The following approved written contract overrides any conflicting text, brief or image styling. The raster is a concept; exact styles must be verified in the actual UI.",
                        json.dumps([{"role": r["id"], "properties": r["properties"]} for r in contract["rules"]], sort_keys=True),
                        "Experiment only on details the written contract does not specify. Never infer a new approved token from a reference image.",
                    ]
                if condition == "anchored":
                    instructions += [
                        "Image 2 is the approved shell. Preserve its visual grammar, navigation, typography, spacing, and surfaces.",
                        "Remaining images are approved component plates. Reuse only their component grammar.",
                        "Use only the current screen and target brief for labels, values, workflow states and actions. Never copy the shell or plate text, including placeholders. Flag any ambiguity for human review.",
                    ]
                request = {
                    "screen": sid, "state": state, "viewport": viewport, "target_kind": spec.get("kind", "screen"),
                    "dimensions": size, "condition": condition, "components": state_components,
                    "images": images, "prompt": "\n".join(instructions),
                    "design_system_revision": pack["revision"], "pack_sha256": pack_hash,
                    "artifact_kind": "concept_only",
                }
                if authoritative:
                    request["style_contract"] = authoritative
                request["request_sha256"] = digest(json.dumps(request, sort_keys=True).encode())
                requests.append(request)
    return {
        "schema": "xenia-image-edit-plan-v1", "product": pack["product"],
        "design_system_revision": pack["revision"], "pack_sha256": pack_hash,
        "requests": requests, "missing_inputs": missing,
        "execution": "Offline only. Resolve image paths against the pack directory; confirm rights and upload authorization separately.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("brief", type=Path)
    parser.add_argument("--screen")
    parser.add_argument("--condition", choices=("anchored", "source-only"), default="anchored")
    parser.add_argument("--spec", type=Path)
    args = parser.parse_args()
    try:
        result = compile_pack(args.pack, args.brief, args.screen, args.condition, args.spec)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if result["missing_inputs"] else 0
    except (OSError, TypeError, KeyError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
