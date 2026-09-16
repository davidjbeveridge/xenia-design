"""Hash-bound evidence primitives for the Xenia runtime.

This module records and checks evidence.  It never executes a renderer, uploads
files, or treats a still image as proof of temporal or listening behavior.
"""
from __future__ import annotations

import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = 1
_RASTER = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif"}
_CONTEXT = ("medium", "viewport", "page", "state", "time", "theme", "reducedmotion", "renderer_version")


def _root(root: str | os.PathLike[str]) -> Path:
    return Path(root).resolve()


def project_path(root: str | os.PathLike[str], relative: str) -> Path:
    if not isinstance(relative, str) or not relative or os.path.isabs(relative):
        raise ValueError("evidence path must be non-empty and project-relative")
    path = (_root(root) / relative).resolve()
    if not path.is_relative_to(_root(root)):
        raise ValueError("evidence path escapes project")
    return path


def file_hash(path: str | os.PathLike[str]) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _metadata(manifest: Mapping[str, Any]) -> dict[str, Any]:
    result = {}
    for key in _CONTEXT:
        if key in manifest:
            result[key] = manifest[key]
    return result


def register_evidence(
    root: str | os.PathLike[str], *, source: str, artifact: str, medium: str,
    kind: str = "render", claim: str = "artifact evidence", renderer: str = "unspecified renderer",
    inspection_status: str = "uninspected", verified: bool = False,
    manifest: Mapping[str, Any] | None = None, **metadata: Any,
) -> dict[str, Any]:
    """Create evidence bound to the current source and artifact bytes."""
    source_path, artifact_path = project_path(root, source), project_path(root, artifact)
    if not source_path.is_file() or not artifact_path.is_file():
        raise ValueError("source and artifact must be existing files")
    if not isinstance(verified, bool):
        raise ValueError("verified must be a boolean")
    if inspection_status not in {"uninspected", "passed", "failed"}:
        raise ValueError("inspection_status must be uninspected, passed, or failed")
    _required_text(claim, "claim"); _required_text(renderer, "renderer")
    record = {
        "schema_version": SCHEMA_VERSION,
        "id": hashlib.sha256(f"{source}:{artifact}".encode()).hexdigest()[:16],
        "kind": _required_text(kind, "kind"), "source": source,
        "source_hash": file_hash(source_path), "artifact": artifact,
        "artifact_hash": file_hash(artifact_path), "medium": _required_text(medium, "medium"),
        "claim": claim, "renderer": renderer, "inspection_status": inspection_status,
        "verified": verified,
    }
    record.update(_metadata(manifest or {})); record.update({k: v for k, v in metadata.items() if k in _CONTEXT})
    if record["verified"] and record["inspection_status"] != "passed":
        raise ValueError("verified evidence requires inspection_status='passed'")
    from .contracts import validate
    validate("Evidence", record)
    return record


def verify_evidence(root: str | os.PathLike[str], evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Re-hash both endpoints and report stale or malformed evidence."""
    reasons: list[str] = []
    try:
        from .contracts import validate
        validate("Evidence", dict(evidence))
    except (ValueError, TypeError) as exc:
        reasons.append(f"invalid evidence: {exc}")
    try:
        source_path = project_path(root, evidence.get("source"))
        artifact_path = project_path(root, evidence.get("artifact"))
        if not source_path.is_file(): reasons.append("source missing")
        if not artifact_path.is_file(): reasons.append("artifact missing")
        if source_path.is_file() and file_hash(source_path) != evidence.get("source_hash"):
            reasons.append("source hash changed")
        if artifact_path.is_file() and file_hash(artifact_path) != evidence.get("artifact_hash"):
            reasons.append("artifact hash changed")
    except (TypeError, ValueError, OSError) as exc:
        reasons.append(str(exc))
    if evidence.get("inspection_status") != "passed": reasons.append("inspection is not passed")
    if evidence.get("verified") and evidence.get("inspection_status") != "passed": reasons.append("verified evidence lacks passed inspection")
    return {"status": "passed" if not reasons else "failed", "reasons": reasons, "evidence": dict(evidence)}


def matches_manifest(evidence: Mapping[str, Any], manifest: Mapping[str, Any]) -> bool:
    """Match every context dimension supplied by the manifest exactly."""
    required = [key for key in _CONTEXT if key in manifest]
    return bool(required) and all(key in evidence and evidence.get(key) == manifest[key] for key in required)


def compare_manifest(evidence: Iterable[Mapping[str, Any]], manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    matched = [dict(item) for item in evidence if matches_manifest(item, manifest)]
    if manifest.get("comparison") or manifest.get("require_comparison"):
        roles = {item.get("comparison_role") for item in matched}
        if len({item.get("artifact") for item in matched}) < 2 or not {"baseline", "candidate"} <= roles:
            return []
    return matched


def _media_status(items: Iterable[Mapping[str, Any]], medium: str, root: str | os.PathLike[str]) -> tuple[bool, list[str]]:
    selected = [item for item in items if item.get("medium") == medium]
    reasons: list[str] = []
    if not selected: return False, [f"missing selected media: {medium}"]
    for item in selected:
        result = verify_evidence(root, item)
        if result["status"] != "passed": reasons.extend(result["reasons"])
    if medium == "video" and not any(item.get("kind") == "temporal" and item.get("inspection_status") == "passed" for item in selected): reasons.append("video temporal inspection is missing")
    if medium == "audio" and not any(item.get("kind") == "listening" and item.get("inspection_status") == "passed" for item in selected): reasons.append("audio listening inspection is missing")
    return not reasons, reasons


def gate(root: str | os.PathLike[str], evidence: Iterable[Mapping[str, Any]], *, required: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return passed, failed, or blocked with reasons and unsupported checks."""
    items = list(evidence); required = required or {}
    reasons: list[str] = []; unimplemented: list[str] = []
    selected_media = required.get("selected_media", [])
    if not selected_media:
        unimplemented.append("selected media requirements are missing")
    media_specs = selected_media.items() if isinstance(selected_media, dict) else ((medium, {}) for medium in selected_media)
    for medium, spec in media_specs:
        ok, errors = _media_status(items, medium, root)
        spec = spec if isinstance(spec, Mapping) else {}
        selected = [item for item in items if item.get("medium") == medium]
        for field in ("source", "preview"):
            if field in spec and not any(item.get(field, item.get("source" if field == "source" else "artifact")) == spec[field] for item in selected):
                errors.append(f"missing selected media {medium} {field}")
        for qa in spec.get("qa", []):
            if not any(item.get("claim") == qa or qa in item.get("qa", []) for item in selected):
                errors.append(f"missing selected media {medium} QA coverage: {qa}")
        ok = not errors
        if not ok: reasons.extend(errors)
    if required.get("comparison_manifest") and len(compare_manifest(items, required["comparison_manifest"])) < (2 if required["comparison_manifest"].get("comparison") or required["comparison_manifest"].get("require_comparison") else 1): reasons.append("comparison manifest has no complete matching evidence")
    for check in required.get("checks", []):
        reports = [item for item in items if item.get("kind") == "web-inspection" and item.get("inspection_status") == "passed"]
        if not reports:
            unimplemented.append(f"missing passed inspection for {check}"); continue
        for item in reports:
            result = verify_evidence(root, item)
            defects = item.get("defects") or item.get("web_defects")
            if result["status"] != "passed" or not isinstance(defects, dict) or check not in defects or item.get("available", {}).get(check) is not True:
                unimplemented.append(f"missing concrete {check} result"); continue
            if not isinstance(defects[check], list): unimplemented.append(f"malformed {check} result")
            elif defects[check]: reasons.append(f"{check} defects detected")
    status = "failed" if reasons else ("blocked" if unimplemented or not items else "passed")
    return {"status": status, "reasons": reasons, "unimplemented_checks": unimplemented}


def build_contact_sheet(root: str | os.PathLike[str], evidence: Iterable[Mapping[str, Any]], *, title: str = "Evidence contact sheet") -> str:
    """Build escaped, local-path-only HTML for raster evidence."""
    cards = []
    for item in evidence:
        path = project_path(root, item.get("artifact", ""))
        if path.suffix.lower() not in _RASTER: continue
        rel = path.relative_to(_root(root)).as_posix()
        cards.append(f'<figure><img src="{html.escape(rel, quote=True)}" alt="{html.escape(str(item.get("claim", "evidence")), quote=True)}"><figcaption>{html.escape(rel)}</figcaption></figure>')
    return "<!doctype html><meta charset=\"utf-8\"><title>" + html.escape(title) + "</title><style>body{font-family:sans-serif}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem}img{max-width:100%;height:auto}</style><section>" + "".join(cards) + "</section>"


def normalize_web_inspection(report: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize measured web defects and reject claims the report did not measure."""
    if not isinstance(report, dict) or not isinstance(report.get("reports"), list) or not report["reports"]: raise ValueError("web inspection report.reports must be a nonempty array")
    defects = {"overflow": [], "contrast": [], "fonts": [], "errors": [], "failed_assets": [], "occlusion": []}
    available = {"overflow": True, "contrast": True, "fonts": True, "errors": False, "failed_assets": False, "occlusion": False}
    for index, row in enumerate(report["reports"]):
        if not isinstance(row, dict): raise ValueError(f"reports[{index}] must be an object")
        counts, evidence = row.get("counts"), row.get("evidence")
        if not isinstance(counts, dict) or not isinstance(evidence, dict): raise ValueError(f"reports[{index}] has invalid counts/evidence")
        label = row.get("name", str(index))
        required_counts = ("horizontal_overflow_elements", "low_contrast_text", "tiny_text")
        if any(key not in counts for key in required_counts): raise ValueError(f"reports[{index}].counts is missing required defect counts")
        if any(type(counts[key]) is not int or counts[key] < 0 for key in required_counts):
            raise ValueError(f"reports[{index}].counts must be nonnegative integers")
        if counts["horizontal_overflow_elements"] or (isinstance(row.get("document"), dict) and row["document"].get("horizontal_overflow_px", 0) > 0): defects["overflow"].append(label)
        if counts["low_contrast_text"]: defects["contrast"].append(label)
        if counts["tiny_text"]: defects["fonts"].append(label)
        occluded = evidence.get("occluded_interactive")
        if occluded is not None:
            if not isinstance(occluded, list): raise ValueError(f"reports[{index}].evidence.occluded_interactive must be an array")
            if occluded: defects["occlusion"].append(label)
        if "errors" in row:
            if not isinstance(row["errors"], list): raise ValueError(f"reports[{index}].errors must be an array")
            defects["errors"].extend(row["errors"])
        observations = row.get("observations")
        if observations is not None:
            if not isinstance(observations, dict): raise ValueError(f"reports[{index}].observations must be an object")
            runtime_errors, failed_assets = observations.get("runtime_errors"), observations.get("failed_assets")
            if not isinstance(runtime_errors, list) or not isinstance(failed_assets, list): raise ValueError(f"reports[{index}].observations is missing runtime_errors or failed_assets")
            defects["errors"].extend(runtime_errors)
            if failed_assets: defects["failed_assets"].append(label)
        if not isinstance(evidence.get("unnamed_interactive", []), list): raise ValueError(f"reports[{index}].evidence.unnamed_interactive must be an array")
    available["errors"] = all(isinstance(row.get("errors"), list) or isinstance(row.get("observations", {}).get("runtime_errors"), list) for row in report["reports"])
    available["failed_assets"] = all(isinstance(row.get("observations", {}).get("failed_assets"), list) for row in report["reports"])
    available["occlusion"] = all(isinstance(row.get("evidence", {}).get("occluded_interactive"), list) for row in report["reports"])
    unsupported = [name for name, measured in available.items() if not measured]
    return {"schema_version": SCHEMA_VERSION, "kind": "web-defect-result", "defects": defects, "available": available, "unsupported": unsupported}


def register_web_inspection(root: str | os.PathLike[str], *, source: str, artifact: str, report: Mapping[str, Any], renderer: str, manifest: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Bind a normalized xenia-web-proof report to its source and artifact."""
    saved_report = json.loads(project_path(root, artifact).read_text(encoding="utf-8"))
    if saved_report != report:
        raise ValueError("inspection report does not match the recorded artifact")
    normalized = normalize_web_inspection(report)
    record = register_evidence(root, source=source, artifact=artifact, medium="web", kind="web-inspection", claim="web defect inspection", renderer=renderer, inspection_status="passed", verified=True, manifest=manifest)
    record["defects"] = normalized["defects"]
    record["available"] = normalized["available"]
    record["unsupported"] = normalized["unsupported"]
    return record
