#!/usr/bin/env python3
"""Offline operations CLI for the Xenia evaluation definition.

It expands, validates, summarizes, and blinds supplied JSON records. It never
calls a model, estimates price, or converts an incomplete definition into a
benchmark claim.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "xenia-design-director"))
from runtime.evaluation import EvaluationError, blind_pair_key, blind_pairs, expand_matrix, summarize_results, validate_run  # noqa: E402


def _load(path: str, *, expect: type) -> Any:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"cannot read JSON file: {path}") from exc
    if not isinstance(value, expect):
        raise EvaluationError(f"{path} must contain a {expect.__name__}")
    return value


def _prerequisites(manifest: Mapping[str, Any]) -> list[str]:
    required = {
        "approved_quality_anchors": "approved quality anchors",
        "frozen_executable_task_fixtures": "frozen executable task fixtures",
        "route_qualifications": "route qualifications",
    }
    missing = list(manifest.get("missing_before_runs", [])) if isinstance(manifest.get("missing_before_runs", []), list) else ["invalid missing_before_runs"]
    for key, label in required.items():
        if not manifest.get(key) and label not in missing:
            missing.append(label)
    return sorted(str(item) for item in missing)


def _write_new_json(path: str, value: Any, *, mode: int) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    except FileExistsError as exc:
        raise EvaluationError(f"output already exists: {target}") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(target, mode)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target


def _validate_records(records: list[Any], manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [validate_run(record, manifest) for record in records]


def command_matrix(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _load(args.manifest, expect=dict)
    rows = expand_matrix(manifest)
    missing = _prerequisites(manifest)
    return {
        "status": "definition_only" if missing else "ready",
        "missing_before_runs": missing,
        "matrix": rows,
        "model_calls": 0,
    }


def command_validate(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _load(args.manifest, expect=dict)
    records = _load(args.records, expect=list)
    valid = _validate_records(records, manifest)
    summary = summarize_results(valid, manifest)
    return {
        "status": summary["status"], "valid_records": len(valid),
        "missing_runs": summary["missing_runs"],
        "primary": summary["primary"], "model_calls": 0,
    }


def command_summarize(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _load(args.manifest, expect=dict)
    records = _load(args.records, expect=list)
    _validate_records(records, manifest)
    summary = summarize_results(records, manifest)
    summary["model_calls"] = 0
    return summary


def command_blind(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _load(args.manifest, expect=dict)
    records = _load(args.records, expect=list)
    valid = _validate_records(records, manifest)
    # The CLI has no route discovery: the caller names the two declared routes
    # to compare, and all other runs remain out of the review packet.
    if args.route_a not in manifest.get("routes", {}) or args.route_b not in manifest.get("routes", {}):
        raise EvaluationError("blind routes must be declared by the manifest")
    paired = [record for record in valid if record["route"] in {args.route_a, args.route_b}]
    # The runtime helper intentionally keeps generic review fields. This public
    # file has the narrower operational contract: immutable evidence identifiers
    # only, so future record extensions cannot disclose routes or model labels.
    public_pairs = []
    for pair in blind_pairs(paired, args.seed):
        public_pairs.append({
            "pair_id": pair["pair_id"], "task_id": pair["task_id"], "seed": pair["seed"],
            "A": {"evidence_hashes": pair["A"]["evidence_hashes"]},
            "B": {"evidence_hashes": pair["B"]["evidence_hashes"]},
        })
    public = {"schema_version": 1, "status": "blinded", "pairs": public_pairs}
    private = {"schema_version": 1, "seed": args.seed, "route_mapping": blind_pair_key(paired, args.seed)}
    # Create public first; remove it if the private mapping cannot be created.
    public_path = _write_new_json(args.public_output, public, mode=0o644)
    try:
        private_path = _write_new_json(args.private_output, private, mode=0o600)
    except Exception:
        public_path.unlink(missing_ok=True)
        raise
    return {"status": "blinded", "pair_count": len(public_pairs), "public_output": str(public_path), "private_output": str(private_path), "model_calls": 0}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    matrix = sub.add_parser("matrix"); matrix.add_argument("--manifest", required=True)
    validate = sub.add_parser("validate-records"); validate.add_argument("--manifest", required=True); validate.add_argument("--records", required=True)
    summary = sub.add_parser("summarize"); summary.add_argument("--manifest", required=True); summary.add_argument("--records", required=True)
    blind = sub.add_parser("blind"); blind.add_argument("--manifest", required=True); blind.add_argument("--records", required=True); blind.add_argument("--seed", required=True, type=int)
    blind.add_argument("--route-a", default="baseline_frontier"); blind.add_argument("--route-b", default="new_terra_luna")
    blind.add_argument("--public-output", required=True); blind.add_argument("--private-output", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        handlers = {"matrix": command_matrix, "validate-records": command_validate, "summarize": command_summarize, "blind": command_blind}
        print(json.dumps(handlers[args.command](args), sort_keys=True, allow_nan=False))
        return 0
    except (EvaluationError, ValueError, OSError) as exc:
        print(json.dumps({"status": "error", "error": str(exc), "model_calls": 0}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
