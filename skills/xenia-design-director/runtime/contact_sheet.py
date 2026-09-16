"""Deterministic, hash-bound baseline/candidate contact sheets.

The sheet is an inspection aid.  It deliberately does not judge visual quality
or promote uninspected evidence to a comparison pass.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping

from PIL import Image, ImageDraw

from .evidence import file_hash, matches_manifest

MAX_INPUT_BYTES = 64 * 1024 * 1024
MAX_INPUT_PIXELS = 24_000_000
MAX_OUTPUT_PIXELS = 12_000_000
CELL_WIDTH = 1200
CELL_HEIGHT = 900
MARGIN = 24
GAP = 24
LABEL_HEIGHT = 36
_FORMATS = {"PNG", "JPEG", "WEBP", "GIF", "BMP"}
_CONTEXT = ("viewport", "page", "state", "theme", "reducedmotion", "renderer_version")


class ContactSheetError(ValueError):
    pass


def _root(root: str | os.PathLike[str]) -> Path:
    return Path(root).resolve()


def _relative(root: Path, value: Any, label: str, *, fresh: bool = False) -> tuple[Path, str]:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ContactSheetError(f"{label} must be a non-empty project-relative path")
    raw = root / value
    probe = raw.parent if fresh else raw
    while probe != root:
        if probe.is_symlink():
            raise ContactSheetError(f"{label} must not traverse a symlink")
        probe = probe.parent
    try:
        resolved = raw.resolve(strict=not fresh)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise ContactSheetError(f"{label} escapes project root") from exc
    if raw.is_symlink():
        raise ContactSheetError(f"{label} must not be a symlink")
    if fresh:
        if raw.exists() or raw.is_symlink():
            raise ContactSheetError(f"{label} already exists; overwrite is forbidden")
    elif not raw.is_file():
        raise ContactSheetError(f"{label} must be an existing regular file")
    return resolved, raw.relative_to(root).as_posix()


def _validate_record(root: Path, record: Mapping[str, Any], role: str) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise ContactSheetError(f"{role} evidence must be an object")
    from .contracts import validate
    try:
        validate("Evidence", dict(record))
    except (TypeError, ValueError) as exc:
        raise ContactSheetError(f"{role} evidence is invalid: {exc}") from exc
    source, source_name = _relative(root, record.get("source"), f"{role} source")
    artifact, artifact_name = _relative(root, record.get("artifact"), f"{role} artifact")
    if file_hash(source) != record.get("source_hash"):
        raise ContactSheetError(f"{role} source hash changed")
    if file_hash(artifact) != record.get("artifact_hash"):
        raise ContactSheetError(f"{role} artifact hash changed")
    if artifact.stat().st_size > MAX_INPUT_BYTES:
        raise ContactSheetError(f"{role} artifact exceeds byte limit")
    try:
        with Image.open(artifact) as opened:
            image_format = opened.format
            width, height = opened.size
            if image_format not in _FORMATS:
                raise ContactSheetError(f"{role} artifact image format is unsupported")
            if width < 1 or height < 1 or width * height > MAX_INPUT_PIXELS:
                raise ContactSheetError(f"{role} artifact image dimensions exceed limits")
            opened.verify()
        with Image.open(artifact) as opened:
            image = opened.convert("RGBA")
            image.load()
    except ContactSheetError:
        raise
    except Exception as exc:
        raise ContactSheetError(f"{role} artifact is not a valid supported image") from exc
    return {"record": dict(record), "source": source_name, "artifact": artifact_name,
            "image": image, "format": image_format, "width": width, "height": height}


def _pair(root: Path, evidence: Iterable[Mapping[str, Any]], manifest: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not isinstance(manifest, Mapping):
        raise ContactSheetError("comparison manifest must be an object")
    context = {key: manifest[key] for key in _CONTEXT if key in manifest}
    for key in ("viewport", "state", "theme"):
        if key not in context:
            raise ContactSheetError(f"comparison manifest must declare {key}")
    matched = [dict(item) for item in evidence if isinstance(item, Mapping) and matches_manifest(item, context)]
    if len(matched) != 2:
        raise ContactSheetError("contact sheet requires exactly one matched baseline and candidate")
    by_role = {item.get("comparison_role"): item for item in matched}
    if set(by_role) != {"baseline", "candidate"}:
        raise ContactSheetError("contact sheet requires exactly identified baseline and candidate evidence")
    baseline = _validate_record(root, by_role["baseline"], "baseline")
    candidate = _validate_record(root, by_role["candidate"], "candidate")
    if baseline["artifact"] == candidate["artifact"]:
        raise ContactSheetError("baseline and candidate artifacts must differ")
    if baseline["source"] != candidate["source"] or baseline["record"]["source_hash"] != candidate["record"]["source_hash"]:
        raise ContactSheetError("baseline and candidate must share the same fresh source context")
    for key in _CONTEXT:
        if baseline["record"].get(key) != candidate["record"].get(key):
            raise ContactSheetError(f"baseline and candidate {key} context differs")
    return baseline, candidate, context


def _contained(image: Image.Image) -> Image.Image:
    ratio = min(CELL_WIDTH / image.width, CELL_HEIGHT / image.height, 1)
    if ratio == 1:
        return image.copy()
    size = (max(1, round(image.width * ratio)), max(1, round(image.height * ratio)))
    return image.resize(size, Image.Resampling.LANCZOS)


def _write_new(path: Path, content: bytes, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".contact-sheet-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content); stream.flush(); os.fsync(stream.fileno())
        # link is create-only, unlike replace: an existing output is never overwritten.
        os.link(temp_name, path)
    except FileExistsError as exc:
        raise ContactSheetError(f"{label} already exists; overwrite is forbidden") from exc
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def create_contact_sheet(root: str | os.PathLike[str], evidence: Iterable[Mapping[str, Any]], manifest: Mapping[str, Any], output: str) -> dict[str, Any]:
    """Write a labelled PNG and receipt for one fresh, manifest-matched pair."""
    project = _root(root)
    baseline, candidate, context = _pair(project, evidence, manifest)
    target, output_name = _relative(project, output, "contact sheet output", fresh=True)
    if target.suffix.lower() != ".png":
        raise ContactSheetError("contact sheet output must be a fresh project-relative PNG")
    state_root = project / ".visual-design"
    if target == state_root or state_root in target.parents:
        raise ContactSheetError("contact sheet output must not use runtime state paths")
    receipt_target, receipt_name = _relative(project, output_name + ".receipt.json", "contact sheet receipt", fresh=True)
    try:
        manifest_bytes = json.dumps(dict(manifest), sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ContactSheetError("comparison manifest must be JSON-serializable") from exc
    if len(manifest_bytes) > 65_536:
        raise ContactSheetError("comparison manifest exceeds byte limit")
    width = CELL_WIDTH * 2 + GAP + MARGIN * 2
    height = CELL_HEIGHT + LABEL_HEIGHT + MARGIN * 2
    if width * height > MAX_OUTPUT_PIXELS:
        raise ContactSheetError("contact sheet exceeds output pixel limit")
    canvas = Image.new("RGBA", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    rendered = []
    for index, (label, item) in enumerate((("Baseline", baseline), ("Candidate", candidate))):
        x = MARGIN + index * (CELL_WIDTH + GAP)
        draw.text((x, MARGIN), label, fill="black")
        image = _contained(item["image"])
        left = x + (CELL_WIDTH - image.width) // 2
        top = MARGIN + LABEL_HEIGHT + (CELL_HEIGHT - image.height) // 2
        canvas.alpha_composite(image, (left, top))
        rendered.append({"role": label.lower(), "offset": {"x": left, "y": top}, "rendered_dimensions": {"width": image.width, "height": image.height}})
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temporary:
        temp_image = Path(temporary.name)
    try:
        canvas.save(temp_image, format="PNG", optimize=False)
        _write_new(target, temp_image.read_bytes(), "contact sheet output")
    finally:
        if temp_image.exists(): temp_image.unlink()
    output_hash = file_hash(target)
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    receipt = {
        "schema_version": 1, "kind": "xenia-contact-sheet", "status": "uninspected",
        "inspection_status": "uninspected", "quality_status": "uninspected", "manifest": dict(manifest),
        "manifest_hash": manifest_hash, "output": output_name, "output_hash": output_hash,
        "pair": [{key: item[key] for key in ("source", "artifact", "format", "width", "height")} | {"role": role, "source_hash": item["record"]["source_hash"], "artifact_hash": item["record"]["artifact_hash"]} for role, item in (("baseline", baseline), ("candidate", candidate))],
        "layout": {"canvas": {"width": width, "height": height}, "cell": {"width": CELL_WIDTH, "height": CELL_HEIGHT}, "labels": ["Baseline", "Candidate"], "rendered": rendered},
    }
    _write_new(receipt_target, (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode("utf-8"), "contact sheet receipt")
    return {"status": "uninspected", "output": output_name, "receipt": receipt_name,
            "output_hash": output_hash, "baseline": baseline["record"]["id"], "candidate": candidate["record"]["id"]}
