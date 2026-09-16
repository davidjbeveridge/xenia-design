"""Hash-bound request and acceptance boundary for host-generated media.

This module never selects, contacts, authenticates with, or downloads from a
provider.  A host tool creates the declared project output, then this boundary
checks the immutable request, output bytes, and constrained media metadata
before accepting the existing runtime request.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import contextlib
import fcntl
import subprocess
from pathlib import Path
from typing import Any, Mapping

from .engine import Runtime, file_hash
from .media import safe_path


_MEDIA = {"image", "video", "audio"}
_RIGHTS = {"owned", "licensed", "public-domain"}
_FORMATS = {
    "image": {"png": ".png", "jpeg": ".jpg", "webp": ".webp"},
    "video": {"mp4": ".mp4", "webm": ".webm"},
    "audio": {"wav": ".wav", "flac": ".flac", "mp3": ".mp3"},
}
_MAX_PROMPT_BYTES = 8_192
_MAX_SOURCES = 16
_MAX_DIMENSION = 8_192


class GenerationError(ValueError):
    pass


def _text(value: Any, field: str, *, limit: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.encode("utf-8")) > limit:
        raise GenerationError(f"{field} must be nonempty bounded text")
    return value


def _json(value: Any, field: str) -> None:
    try:
        encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise GenerationError(f"{field} must be finite JSON") from exc
    if len(encoded) > 8_192:
        raise GenerationError(f"{field} exceeds byte limit")


def _regular(root: Path, name: str, *, exists: bool | None) -> Path:
    path = safe_path(root, name)
    raw = root / name
    if raw.is_symlink() or path.is_symlink():
        raise GenerationError("generation paths must not be symlinks")
    if exists is True:
        if not path.is_file():
            raise GenerationError("declared generation file is missing or not regular")
    elif exists is False and (path.exists() or path.is_symlink()):
        raise GenerationError("generation output and manifest must be new")
    return path


@contextlib.contextmanager
def _operation_lock(runtime: Runtime, stage_id: str):
    """Serialize one generation operation without nesting Runtime's state lock."""
    if not isinstance(stage_id, str) or not stage_id:
        raise GenerationError("generation stage id must be nonempty text")
    runtime.root.mkdir(parents=True, exist_ok=True)
    token = hashlib.sha256(stage_id.encode("utf-8")).hexdigest()[:24]
    path = runtime.root / f".generation-{token}.lock"
    if path.is_symlink():
        raise GenerationError("generation operation lock must not be a symlink")
    with path.open("a+", encoding="utf-8") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise GenerationError("generation operation is already running for this stage") from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def _capability(value: Any, medium: str, provider: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise GenerationError("capability must be an object")
    allowed = {"provider", "media", "installed", "authenticated", "tested", "evidence", "generation_authorized"}
    if set(value) != allowed:
        raise GenerationError("capability must use the explicit allowlisted fields")
    if _text(value.get("provider"), "capability.provider") != provider:
        raise GenerationError("capability provider must match generation provider")
    media = value.get("media")
    if not isinstance(media, list) or len(media) > len(_MEDIA) or any(not isinstance(item, str) or item not in _MEDIA for item in media) or len(set(media)) != len(media):
        raise GenerationError("capability.media must be a unique supported media list")
    if medium not in media:
        raise GenerationError("capability does not support requested medium")
    if any(value.get(field) is not True for field in ("installed", "authenticated", "tested", "generation_authorized")):
        raise GenerationError("generation requires installed, authenticated, tested, and authorized capability")
    evidence = value.get("evidence")
    if not isinstance(evidence, Mapping) or set(evidence) != {"checked_at", "reference_hash"}:
        raise GenerationError("capability evidence requires checked_at and reference_hash")
    _text(evidence.get("checked_at"), "capability.evidence.checked_at")
    reference_hash = evidence.get("reference_hash")
    if not isinstance(reference_hash, str) or len(reference_hash) != 64 or any(char not in "0123456789abcdef" for char in reference_hash.lower()):
        raise GenerationError("capability evidence reference_hash must be SHA256")
    return {key: value[key] for key in allowed}


def _constraints(medium: str, value: Any, output: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise GenerationError("constraints must be an object")
    if medium == "image":
        allowed = {"format", "dimensions"}
    elif medium == "video":
        allowed = {"format", "dimensions", "duration_seconds"}
    else:
        allowed = {"format", "duration_seconds"}
    if set(value) != allowed:
        raise GenerationError("generation constraints must use the fixed fields for its medium")
    fmt = value.get("format")
    if not isinstance(fmt, str) or fmt not in _FORMATS[medium]:
        raise GenerationError("unsupported generation output format")
    suffix = Path(output).suffix.lower()
    valid_suffixes = {extension for name, extension in _FORMATS[medium].items() if name == fmt}
    if suffix not in valid_suffixes:
        raise GenerationError("output extension must match generation format")
    result = {"format": fmt}
    if medium in {"image", "video"}:
        dimensions = value.get("dimensions")
        if not isinstance(dimensions, list) or len(dimensions) != 2 or any(type(item) is not int or not 1 <= item <= _MAX_DIMENSION for item in dimensions):
            raise GenerationError("dimensions must be two bounded positive integers")
        result["dimensions"] = list(dimensions)
    if medium in {"video", "audio"}:
        duration = value.get("duration_seconds")
        if not isinstance(duration, list) or len(duration) != 2 or any(isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) for item in duration):
            raise GenerationError("duration_seconds must be a finite [minimum, maximum] pair")
        minimum, maximum = float(duration[0]), float(duration[1])
        lower, upper = (10.0, 15.0) if medium == "video" else (15.0, 30.0)
        if not lower <= minimum <= maximum <= upper:
            raise GenerationError(f"{medium} duration must remain within {lower:g}–{upper:g} seconds")
        result["duration_seconds"] = [minimum, maximum]
    return result


def _sources(root: Path, stage: Mapping[str, Any], value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list) or not 1 <= len(value) <= _MAX_SOURCES:
        raise GenerationError("sources must contain one to sixteen declared sources")
    seen: set[str] = set(); items: list[dict[str, str]] = []
    declared = set(stage.get("inputs", []))
    for item in value:
        if not isinstance(item, Mapping) or set(item) != {"path", "role"}:
            raise GenerationError("source entries require exact path and role fields")
        name = _text(item.get("path"), "source.path")
        if name not in declared or name in seen:
            raise GenerationError("sources must be unique declared stage inputs")
        path = _regular(root, name, exists=True)
        items.append({"path": name, "role": _text(item.get("role"), "source.role"), "sha256": file_hash(path)})
        seen.add(name)
    return items


def _rights(value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping) or set(value) != {"status", "evidence"}:
        raise GenerationError("rights require explicit status and evidence")
    if not isinstance(value.get("status"), str) or value.get("status") not in _RIGHTS:
        raise GenerationError("generation requires known production rights")
    return {"status": value["status"], "evidence": _text(value.get("evidence"), "rights.evidence")}


def _seed(value: Any) -> dict[str, Any]:
    if value is None:
        return {"availability": "unavailable", "value": None}
    if type(value) is not int or not 0 <= value < 2**64:
        raise GenerationError("seed must be an unsigned 64-bit integer or null")
    return {"availability": "known", "value": value}


def _stage(runtime: Runtime, stage_id: str) -> dict[str, Any]:
    state = runtime.status()
    stage = next((item for item in state.get("stages", []) if item.get("id") == stage_id), None)
    if not isinstance(stage, dict):
        raise GenerationError("unknown generation stage")
    if stage.get("execution_class") != "host":
        raise GenerationError("generation requires a host stage")
    return stage


def _spec(runtime: Runtime, stage: Mapping[str, Any], spec: Any, capability: Any, *, fresh_outputs: bool) -> dict[str, Any]:
    if not isinstance(spec, Mapping):
        raise GenerationError("generation spec must be an object")
    allowed = {"medium", "provider", "output", "manifest", "prompt", "seed", "sources", "rights", "constraints"}
    if set(spec) != allowed:
        raise GenerationError("generation spec must use the fixed fields")
    medium = spec.get("medium")
    if not isinstance(medium, str) or medium not in _MEDIA:
        raise GenerationError("generation medium must be image, video, or audio")
    provider = _text(spec.get("provider"), "provider")
    output_name, manifest_name = _text(spec.get("output"), "output"), _text(spec.get("manifest"), "manifest")
    if output_name == manifest_name or set(stage.get("outputs", [])) != {output_name, manifest_name} or len(stage.get("outputs", [])) != 2:
        raise GenerationError("stage outputs must declare exactly the generation output and manifest")
    root = runtime.project
    expected_existence = False if fresh_outputs else None
    _regular(root, output_name, exists=expected_existence); _regular(root, manifest_name, exists=expected_existence)
    prompt = _text(spec.get("prompt"), "prompt", limit=_MAX_PROMPT_BYTES)
    result = {
        "kind": "host-media-generation",
        "version": 1,
        "medium": medium,
        "provider": provider,
        "output": output_name,
        "manifest": manifest_name,
        "prompt": prompt,
        "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "seed": _seed(spec.get("seed")),
        "sources": _sources(root, stage, spec.get("sources")),
        "rights": _rights(spec.get("rights")),
        "constraints": _constraints(medium, spec.get("constraints"), output_name),
        "capability": _capability(capability, medium, provider),
    }
    _json(result, "generation packet")
    return result


def _packet(request: Mapping[str, Any]) -> dict[str, Any]:
    packet = request.get("packet") if isinstance(request, Mapping) else None
    if not isinstance(packet, Mapping) or packet.get("kind") != "host-media-generation":
        raise GenerationError("pending request is not a media generation request")
    required = {"version", "kind", "medium", "provider", "output", "manifest", "prompt", "prompt_hash", "seed", "sources", "rights", "constraints", "capability", "packet_hash"}
    if set(packet) != required:
        raise GenerationError("pending media request has an invalid packet shape")
    return dict(packet)


def request_generation(runtime: Runtime, stage_id: str, spec: Mapping[str, Any], capability: Mapping[str, Any]) -> dict[str, Any]:
    """Persist one immutable, externally executable host-tool request.

    Calling this repeatedly with the same request returns the pending request;
    it performs no provider dispatch itself.
    """
    with _operation_lock(runtime, stage_id):
        stage = _stage(runtime, stage_id)
        state = runtime.status()
        current = state.get("receipts", {}).get(stage_id)
        pending = isinstance(current, Mapping) and current.get("status") == "running" and isinstance(current.get("request"), Mapping)
        packet = _spec(runtime, stage, spec, capability, fresh_outputs=not pending)
        packet["packet_hash"] = hashlib.sha256(json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        request = runtime.request(stage_id, packet, model="media-provider:" + packet["provider"], effort="host-tool",
                                  max_output_tokens=256, max_output_bytes=4_096)
        stored = _packet(request)
        if stored.get("packet_hash") != packet["packet_hash"]:
            raise GenerationError("a different immutable media request is already pending")
        return request


def _response(packet: Mapping[str, Any], value: Any) -> tuple[dict[str, Any], str, str | None]:
    if not isinstance(value, Mapping):
        raise GenerationError("generation response must be an object")
    allowed = {"completed", "packet_hash", "output", "output_hash", "actual_provider", "provider_receipt", "latency_ms", "attempts"}
    if set(value) != allowed or value.get("completed") is not True or value.get("packet_hash") != packet.get("packet_hash"):
        raise GenerationError("generation response must match the immutable request")
    if value.get("output") != packet.get("output"):
        raise GenerationError("generation response output must be the declared output")
    output_hash = value.get("output_hash")
    if not isinstance(output_hash, str) or len(output_hash) != 64 or any(char not in "0123456789abcdef" for char in output_hash.lower()):
        raise GenerationError("generation response requires a SHA256 output_hash")
    actual = value.get("actual_provider")
    if actual is not None:
        actual = _text(actual, "actual_provider")
    receipt = value.get("provider_receipt")
    if not isinstance(receipt, Mapping) or set(receipt) != {"status", "reference_hash"} or receipt.get("status") != "completed":
        raise GenerationError("generation response requires a bounded completed provider receipt")
    reference_hash = receipt.get("reference_hash")
    if not isinstance(reference_hash, str) or len(reference_hash) != 64 or any(char not in "0123456789abcdef" for char in reference_hash.lower()):
        raise GenerationError("provider receipt reference_hash must be SHA256")
    latency, attempts = value.get("latency_ms"), value.get("attempts")
    if latency is not None and (type(latency) is not int or latency < 0) or type(attempts) is not int or attempts < 1:
        raise GenerationError("generation latency must be null or nonnegative and attempts must be positive")
    return dict(receipt), output_hash.lower(), actual


def _image_dimensions(path: Path) -> dict[str, Any]:
    try:
        from PIL import Image
        with Image.open(path) as checked:
            image_format = checked.format
            checked.verify()
        with Image.open(path) as image:
            image.load()
            width, height = image.size
    except Exception as exc:
        raise GenerationError("Pillow could not inspect generated image") from exc
    if not isinstance(image_format, str):
        raise GenerationError("Pillow could not identify generated image format")
    return {"dimensions": [width, height], "format": image_format.lower()}


def _probe_media(path: Path, medium: str) -> dict[str, Any]:
    from .media import inspect_media
    try:
        probe = inspect_media(path.parent, path.name).get("probe", {})
    except Exception as exc:
        raise GenerationError(f"ffprobe could not inspect generated {medium}") from exc
    streams = probe.get("streams") if isinstance(probe, Mapping) else None
    if not isinstance(streams, list):
        raise GenerationError("ffprobe output lacks streams")
    kind = "video" if medium == "video" else "audio"
    stream = next((item for item in streams if isinstance(item, Mapping) and item.get("codec_type") == kind), None)
    if not isinstance(stream, Mapping):
        raise GenerationError(f"generated output lacks a {kind} stream")
    duration = (probe.get("format") or {}).get("duration") if isinstance(probe.get("format"), Mapping) else None
    try:
        value = float(duration)
    except (TypeError, ValueError) as exc:
        raise GenerationError("ffprobe output lacks a finite duration") from exc
    if not math.isfinite(value) or value <= 0:
        raise GenerationError("ffprobe output lacks a finite duration")
    format_name = (probe.get("format") or {}).get("format_name") if isinstance(probe.get("format"), Mapping) else None
    if not isinstance(format_name, str) or not format_name:
        raise GenerationError("ffprobe output lacks a container format")
    result = {"duration_seconds": value, "format_names": sorted(format_name.lower().split(","))}
    if medium == "video":
        width, height = stream.get("width"), stream.get("height")
        if type(width) is not int or type(height) is not int:
            raise GenerationError("ffprobe output lacks video dimensions")
        if _video_frame_count(path) < 2:
            raise GenerationError("generated video is a still frame, not temporal media")
        result["dimensions"] = [width, height]
    return result


def _video_frame_count(path: Path) -> int:
    """Require ffprobe to count decoded frames, not only container metadata."""
    from .media import tool_path
    try:
        result = subprocess.run(
            [tool_path("ffprobe"), "-v", "error", "-count_frames", "-select_streams", "v:0",
             "-show_entries", "stream=nb_read_frames", "-of", "json", str(path)],
            capture_output=True, text=True, check=False, timeout=15,
        )
        data = json.loads(result.stdout) if result.returncode == 0 else {}
        streams = data.get("streams") if isinstance(data, Mapping) else None
        value = streams[0].get("nb_read_frames") if isinstance(streams, list) and streams and isinstance(streams[0], Mapping) else None
        count = int(value)
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise GenerationError("ffprobe could not count generated video frames") from exc
    if count < 0:
        raise GenerationError("ffprobe returned an invalid video frame count")
    return count


def _validate_output(root: Path, packet: Mapping[str, Any], expected_hash: str) -> tuple[Path, dict[str, Any]]:
    output = _regular(root, packet["output"], exists=True)
    if file_hash(output) != expected_hash:
        raise GenerationError("generated output hash does not match response")
    constraints = packet["constraints"]
    if packet["medium"] == "image":
        actual = _image_dimensions(output)
    else:
        actual = _probe_media(output, packet["medium"])
    expected_format = constraints["format"]
    if packet["medium"] == "image":
        if actual.get("format") != expected_format:
            raise GenerationError("generated image format does not match the requested constraints")
    elif expected_format not in actual.get("format_names", []):
        raise GenerationError("generated container format does not match the requested constraints")
    if packet["medium"] in {"image", "video"} and actual.get("dimensions") != constraints["dimensions"]:
        raise GenerationError("generated dimensions do not match the requested constraints")
    if packet["medium"] in {"audio", "video"}:
        minimum, maximum = constraints["duration_seconds"]
        if not minimum <= actual["duration_seconds"] <= maximum:
            raise GenerationError("generated duration does not match the requested constraints")
    return output, actual


def _sources_current(root: Path, sources: list[Mapping[str, Any]]) -> None:
    for source in sources:
        path = _regular(root, source["path"], exists=True)
        if file_hash(path) != source["sha256"]:
            raise GenerationError("generation source changed after request")


def _write_new_manifest(root: Path, name: str, manifest: Mapping[str, Any]) -> Path:
    path = _regular(root, name, exists=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path = _regular(root, name, exists=False)
    fd, temporary = tempfile.mkstemp(prefix=".generation-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            raise GenerationError("generation manifest appeared during acceptance") from None
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path


def _fail_rejected_response(runtime: Runtime, stage_id: str, error: GenerationError) -> None:
    """Finalize a known-invalid host result; pending requests stay pending until a result arrives."""
    try:
        state = runtime.status()
        receipt = state.get("receipts", {}).get(stage_id)
        if isinstance(receipt, Mapping) and receipt.get("status") == "running" and isinstance(receipt.get("request"), Mapping):
            runtime.fail_request(stage_id, error, availability="failed")
    except Exception:
        # The original contract error is more useful than an incidental
        # persistence race; Runtime.accept/fail_request owns its own locking.
        pass


def accept_generation(runtime: Runtime, stage_id: str, response: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a host-created binary and accept the pending immutable request."""
    manifest_path: Path | None = None; created_manifest = False
    with _operation_lock(runtime, stage_id):
        try:
            state = runtime.status()
            receipt = state.get("receipts", {}).get(stage_id)
            if not isinstance(receipt, Mapping) or receipt.get("status") != "running":
                raise GenerationError("generation stage has no pending request")
            packet = _packet(receipt.get("request", {}))
            provider_receipt, output_hash, actual_provider = _response(packet, response)
            _sources_current(runtime.project, packet["sources"])
            output, actual = _validate_output(runtime.project, packet, output_hash)
            manifest_path = _regular(runtime.project, packet["manifest"], exists=False)
            manifest = {
            "schema_version": 1,
            "kind": "host-media-generation-manifest",
            "request_packet_hash": packet["packet_hash"],
            "medium": packet["medium"],
            "requested_provider": packet["provider"],
            "actual_provider": actual_provider if actual_provider is not None else "unknown",
            "capability": packet["capability"],
            "prompt": packet["prompt"],
            "prompt_hash": packet["prompt_hash"],
            "seed": packet["seed"],
            "sources": packet["sources"],
            "rights": packet["rights"],
            "constraints": packet["constraints"],
            "output": {"path": packet["output"], "sha256": file_hash(output), **actual},
            "provider_receipt": provider_receipt,
            "inspection": "uninspected",
            }
            manifest_path = _write_new_manifest(runtime.project, packet["manifest"], manifest); created_manifest = True
            host_response = {
            "completed": True,
            "packet_hash": packet["packet_hash"],
            "text": "host media generation accepted",
            "telemetry": {"actual_model": actual_provider, "actual_effort": "host-tool", "input_tokens": None, "output_tokens": None, "total_tokens": None},
            "latency_ms": response["latency_ms"], "attempts": response["attempts"],
            }
            return runtime.accept(stage_id, host_response)
        except GenerationError as exc:
            _fail_rejected_response(runtime, stage_id, exc)
            raise
        except Exception:
            if created_manifest and manifest_path is not None and manifest_path.exists() and not manifest_path.is_symlink():
                manifest_path.unlink()
            raise
