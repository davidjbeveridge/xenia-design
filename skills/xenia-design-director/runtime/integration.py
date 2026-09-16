"""Thin composition APIs for the Xenia runtime's local tools and evidence gates."""
from __future__ import annotations

import hashlib
import math
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import re
import time
from typing import Any, Iterable, Mapping

from .engine import Runtime, contained, file_hash, write_atomic
from .contracts import canonical_hash, validate
from .evidence import compare_manifest, gate, project_path, verify_evidence
from .campaign_package import verify_campaign_package
from .media import safe_path
from .packets import HostAdapter, OllamaAdapter


class IntegrationError(ValueError):
    pass


_MAX_ARTIFACT_BYTES = 64 * 1024
_MAX_ARTIFACT_TOTAL_BYTES = 256 * 1024
_MAX_CONTENT_SCHEMA_BYTES = 16 * 1024
_MAX_SCHEMA_DEPTH = 8
_MAX_SCHEMA_PROPERTIES = 32
_MAX_SCHEMA_ITEMS = 128


def _local_artifact_schema(outputs: Iterable[str]) -> dict[str, Any]:
    """The only response format accepted for local artifact-writing stages."""
    names = list(outputs)
    return {
        "type": "object", "additionalProperties": False, "required": ["artifacts"],
        "properties": {"artifacts": {
            "type": "array", "minItems": len(names), "maxItems": len(names),
            "items": {"type": "object", "additionalProperties": False,
                      "required": ["path", "content", "base_hash"],
                      "properties": {"path": {"type": "string", "enum": names},
                                     "content": {},
                                     "base_hash": {"type": ["string", "null"]}}},
        }},
    }


def _content_schema(packet: Mapping[str, Any]) -> dict[str, Any]:
    """Accept a small, deterministic JSON Schema subset for content-only mode."""
    contract = packet.get("output_contract") if isinstance(packet, Mapping) else None
    if not isinstance(contract, Mapping): raise IntegrationError("content artifact mode requires an object output_contract schema")
    source = contract.get("content_schema") if "content_schema" in contract else contract
    if not isinstance(source, Mapping): raise IntegrationError("content artifact mode requires an output_contract JSON schema")
    try:
        encoded = json.dumps(dict(source), ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise IntegrationError("content schema must be finite JSON") from exc
    if len(encoded) > _MAX_CONTENT_SCHEMA_BYTES: raise IntegrationError("content schema exceeds byte limit")
    schema = json.loads(encoded)
    _validate_schema_shape(schema)
    return schema


def _validate_schema_shape(schema: Any, depth: int = 0) -> None:
    if depth > _MAX_SCHEMA_DEPTH or not isinstance(schema, dict): raise IntegrationError("content schema is not a bounded object schema")
    kind = schema.get("type")
    if kind not in {"object", "array", "string", "integer", "number", "boolean", "null"}: raise IntegrationError("content schema type is unsupported")
    common = {"type", "enum"}
    if kind == "object":
        if set(schema) - (common | {"properties", "required", "additionalProperties", "minProperties", "maxProperties"}): raise IntegrationError("content object schema has unsupported fields")
        props, required = schema.get("properties"), schema.get("required")
        if not isinstance(props, dict) or not props or len(props) > _MAX_SCHEMA_PROPERTIES or not all(isinstance(key, str) and key for key in props): raise IntegrationError("content object schema properties are invalid")
        if not isinstance(required, list) or len(required) > len(props) or any(not isinstance(key, str) for key in required) or not set(required) <= set(props): raise IntegrationError("content object schema required fields are invalid")
        if schema.get("additionalProperties") is not False: raise IntegrationError("content object schema must forbid additional properties")
        for value in props.values(): _validate_schema_shape(value, depth + 1)
    elif kind == "array":
        if set(schema) - (common | {"items", "minItems", "maxItems"}): raise IntegrationError("content array schema has unsupported fields")
        if not isinstance(schema.get("items"), dict): raise IntegrationError("content array schema requires items")
        _validate_schema_shape(schema["items"], depth + 1)
        for key in ("minItems", "maxItems"):
            if key in schema and (type(schema[key]) is not int or not 0 <= schema[key] <= _MAX_SCHEMA_ITEMS): raise IntegrationError("content array schema bounds are invalid")
        if schema.get("minItems", 0) > schema.get("maxItems", _MAX_SCHEMA_ITEMS): raise IntegrationError("content array schema bounds are invalid")
    elif kind == "string":
        if set(schema) - (common | {"minLength", "maxLength"}): raise IntegrationError("content string schema has unsupported fields")
        for key in ("minLength", "maxLength"):
            if key in schema and (type(schema[key]) is not int or not 0 <= schema[key] <= _MAX_ARTIFACT_BYTES): raise IntegrationError("content string schema bounds are invalid")
        if schema.get("minLength", 0) > schema.get("maxLength", _MAX_ARTIFACT_BYTES): raise IntegrationError("content string schema bounds are invalid")
    elif kind in {"integer", "number"}:
        if set(schema) - (common | {"minimum", "maximum"}): raise IntegrationError("content number schema has unsupported fields")
        for key in ("minimum", "maximum"):
            if key in schema and (isinstance(schema[key], bool) or not isinstance(schema[key], (int, float)) or not math.isfinite(schema[key])): raise IntegrationError("content number schema bounds are invalid")
        if schema.get("minimum", float("-inf")) > schema.get("maximum", float("inf")): raise IntegrationError("content number schema bounds are invalid")
    elif set(schema) - common:
        raise IntegrationError("content scalar schema has unsupported fields")
    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"] or len(schema["enum"]) > _MAX_SCHEMA_PROPERTIES): raise IntegrationError("content schema enum is invalid")


def _validate_content(value: Any, schema: Mapping[str, Any], path: str = "$") -> None:
    kind = schema["type"]
    valid = {"object": isinstance(value, dict), "array": isinstance(value, list), "string": isinstance(value, str),
             "integer": type(value) is int, "number": isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value),
             "boolean": type(value) is bool, "null": value is None}[kind]
    if not valid: raise IntegrationError(f"content does not satisfy schema at {path}")
    if "enum" in schema and value not in schema["enum"]: raise IntegrationError(f"content enum does not match at {path}")
    if kind == "object":
        properties = schema["properties"]
        if set(value) - set(properties) or any(key not in value for key in schema["required"]): raise IntegrationError(f"content object fields do not match at {path}")
        for key, item in value.items(): _validate_content(item, properties[key], path + "." + key)
    elif kind == "array":
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", _MAX_SCHEMA_ITEMS): raise IntegrationError(f"content array length does not match at {path}")
        for index, item in enumerate(value): _validate_content(item, schema["items"], f"{path}[{index}]")
    elif kind == "string" and not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", _MAX_ARTIFACT_BYTES): raise IntegrationError(f"content string length does not match at {path}")
    elif kind in {"integer", "number"} and not schema.get("minimum", float("-inf")) <= value <= schema.get("maximum", float("inf")): raise IntegrationError(f"content number bounds do not match at {path}")


def _write_local_artifacts(runtime: Runtime, stage_id: str, text: str) -> None:
    """Apply a bounded, compare-and-write response payload to declared JSON outputs."""
    try:
        payload = json.loads(text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise IntegrationError("local response must be JSON with typed artifacts") from exc
    if not isinstance(payload, dict) or set(payload) != {"artifacts"} or not isinstance(payload["artifacts"], list):
        raise IntegrationError("local response must contain only an artifacts array")
    state = runtime.read()
    stage = next((item for item in state["stages"] if item["id"] == stage_id), None)
    receipt = state["receipts"].get(stage_id)
    if not stage or not receipt or receipt.get("status") != "running":
        raise IntegrationError("local response has no pending request")
    expected = receipt.get("artifact_bases")
    if not isinstance(expected, dict) or set(expected) != set(stage["outputs"]):
        raise IntegrationError("pending request lacks declared output base hashes")
    by_path: dict[str, Mapping[str, Any]] = {}
    total = 0
    for item in payload["artifacts"]:
        if not isinstance(item, dict) or set(item) != {"path", "content", "base_hash"}:
            raise IntegrationError("each local artifact requires only path, content, and base_hash")
        name = item["path"]
        if not isinstance(name, str) or name in by_path: raise IntegrationError("local artifact paths must be unique strings")
        try:
            encoded = json.dumps(item["content"], ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise IntegrationError("local artifact content must be finite JSON") from exc
        if len(encoded) > _MAX_ARTIFACT_BYTES: raise IntegrationError("local artifact exceeds byte limit")
        total += len(encoded)
        by_path[name] = item
    if total > _MAX_ARTIFACT_TOTAL_BYTES or set(by_path) != set(stage["outputs"]):
        raise IntegrationError("local response artifacts must exactly match declared outputs within byte limits")
    # Validate every target and base before modifying any output.
    targets: list[tuple[Path, Mapping[str, Any]]] = []
    for name in stage["outputs"]:
        raw = runtime.project / name
        target = contained(runtime.project, name)
        probe = raw
        while probe != runtime.project:
            if probe.is_symlink(): raise IntegrationError("local artifact target must not traverse a symlink")
            probe = probe.parent
        item = by_path[name]; base = expected[name]
        if item["base_hash"] != base: raise IntegrationError("local artifact base_hash does not match durable request")
        current = file_hash(target) if target.exists() and target.is_file() else None
        if target.exists() and not target.is_file(): raise IntegrationError("local artifact target must be a regular file or absent")
        if current != base: raise IntegrationError("local artifact target changed after request")
        targets.append((target, item))
    for target, item in targets:
        write_atomic(target, item["content"])


def _write_local_content(runtime: Runtime, stage_id: str, text: str, schema: Mapping[str, Any]) -> None:
    """Validate bare model content, then add controller-owned path/base metadata."""
    try:
        content = json.loads(text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise IntegrationError("content-mode local response must be JSON") from exc
    _validate_content(content, schema)
    state = runtime.read(); stage = next((item for item in state["stages"] if item["id"] == stage_id), None)
    receipt = state.get("receipts", {}).get(stage_id)
    if not isinstance(stage, dict) or len(stage.get("outputs", [])) != 1 or not isinstance(receipt, Mapping):
        raise IntegrationError("content artifact mode requires exactly one pending output")
    output = stage["outputs"][0]; bases = receipt.get("artifact_bases")
    if not isinstance(bases, Mapping) or set(bases) != {output}: raise IntegrationError("content artifact request lacks one durable output base hash")
    wrapped = {"artifacts": [{"path": output, "content": content, "base_hash": bases[output]}]}
    _write_local_artifacts(runtime, stage_id, json.dumps(wrapped, ensure_ascii=False, separators=(",", ":")))


def _record_artifact_mode(runtime: Runtime, stage_id: str, mode: str, schema: Mapping[str, Any]) -> None:
    """Persist the controller-selected interpretation before a local HTTP call."""
    with runtime.lock():
        state = runtime.read(); receipt = state.get("receipts", {}).get(stage_id)
        if not isinstance(receipt, dict) or receipt.get("status") != "running": raise IntegrationError("local request is no longer pending")
        receipt["artifact_mode"] = mode
        if mode == "content": receipt["content_schema"] = dict(schema)
        write_atomic(runtime.path, state)


def _fail_after_local_response(runtime: Runtime, stage_id: str, response: Any, error: Exception) -> None:
    """Retain actual local model telemetry when its typed artifact is rejected."""
    with runtime.lock():
        state = runtime.read(); receipt = state.get("receipts", {}).get(stage_id)
        stage = next((item for item in state.get("stages", []) if item.get("id") == stage_id), None)
        if not isinstance(receipt, dict) or not isinstance(stage, dict) or receipt.get("status") != "running":
            return
        started = receipt.get("timing", {}).get("started_at", time.time())
        elapsed = max(0.0, time.time() - started) if isinstance(started, (int, float)) else 0.0
        timing = {"started_at": started, "elapsed_seconds": elapsed}
        if response.latency_ms is not None:
            timing["latency_ms"] = response.latency_ms
        receipt.update({"status": "failed", "error": str(error), "model": response.telemetry.actual_model,
                        "availability": {"status": "known", "completed": bool(response.completed)},
                        "usage": response.telemetry.as_dict(), "response_text_hash": canonical_hash(response.text),
                        "model_attempts": response.attempts, "timing": timing})
        validate("Receipt", receipt); stage["status"] = "failed"; runtime._finalize_attempt(state, receipt)
        state.get("processes", {}).pop(stage_id, None); write_atomic(runtime.path, state)


def run_local(runtime: Runtime, stage_id: str, packet: Mapping[str, Any], *, model: str,
              effort: str = "low", adapter: OllamaAdapter | None = None,
              max_output_tokens: int = 2048, max_output_bytes: int = 16_384,
              failure_record: str | None = None,
              response_format: Mapping[str, Any] | None = None,
              timeout_seconds: float | None = None,
              artifact_mode: str = "typed",
              routing_task: str = "bounded coding") -> dict[str, Any]:
    """Persist a local request before one bounded Ollama call, then accept its receipt.

    A pre-existing running request is deliberately not retried: it may represent
    an interrupted HTTP call whose remote outcome cannot be known.
    """
    state = runtime.read()
    previous = state["receipts"].get(stage_id)
    if previous and previous.get("status") == "running" and previous.get("request"):
        raise IntegrationError("local model request is already pending; reconcile or resume explicitly")
    stage = next((item for item in state["stages"] if item["id"] == stage_id), None)
    if not stage: raise IntegrationError("unknown local stage")
    if artifact_mode not in {"typed", "content"}: raise IntegrationError("artifact_mode must be typed or content")
    if timeout_seconds is not None and (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 60):
        raise IntegrationError("local timeout must be a finite number from 0 to 60 seconds")
    if artifact_mode == "content":
        if len(stage["outputs"]) != 1: raise IntegrationError("content artifact mode requires exactly one declared output")
        local_format = _content_schema(packet)
    else:
        local_format = _local_artifact_schema(stage["outputs"])
    if response_format is not None and dict(response_format) != local_format:
        raise IntegrationError("local artifact stages require the registered typed-artifact response format")
    request_data = runtime.request(stage_id, packet, model=model, effort=effort,
                                   max_output_tokens=max_output_tokens, max_output_bytes=max_output_bytes,
                                   failure_record=failure_record, response_format=local_format,
                                   routing_task=routing_task)
    _record_artifact_mode(runtime, stage_id, artifact_mode, local_format)
    request = HostAdapter().emit_request(request_data["packet"], model=request_data["requested_model"],
                                         effort=request_data["requested_effort"],
                                         max_output_tokens=request_data["max_output_tokens"],
                                         max_output_bytes=request_data["max_output_bytes"],
                                         failure_record=request_data.get("failure_record"),
                                         response_format=request_data.get("response_format"))
    response = None
    try:
        started = runtime.read()["receipts"].get(stage_id, {}).get("timing", {}).get("started_at")
        limit = stage["budget"]["max_active_seconds"]
        remaining = float(limit) - (time.time() - started if isinstance(started, (int, float)) else float(limit))
        if remaining <= 0:
            raise IntegrationError("local stage active-time budget expired before model call")
        requested_timeout = 5.0 if timeout_seconds is None else float(timeout_seconds)
        if requested_timeout > float(limit) or requested_timeout > 60:
            raise IntegrationError("local timeout exceeds stage budget")
        active_timeout = min(requested_timeout, remaining)
        if adapter is not None and abs(adapter.timeout - active_timeout) > 1e-6:
            raise IntegrationError("provided local adapter timeout does not match the bounded request")
        runtime.begin_local_process(stage_id)
        response = (adapter or OllamaAdapter(timeout=active_timeout)).complete(request)
        if artifact_mode == "content": _write_local_content(runtime, stage_id, response.text, local_format)
        else: _write_local_artifacts(runtime, stage_id, response.text)
        data = {"completed": response.completed, "packet_hash": response.packet_hash, "text": response.text,
                "telemetry": response.telemetry.as_dict(), "latency_ms": response.latency_ms,
                "attempts": response.attempts}
        return runtime.accept(stage_id, data)
    except Exception as exc:
        # `accept` persists its own validation failure.  Only a transport
        # failure leaves the durable request in the pending state.
        current = runtime.read()["receipts"].get(stage_id, {})
        if response is not None:
            _fail_after_local_response(runtime, stage_id, response, exc)
        elif current.get("status") == "running" and current.get("request"):
            runtime.fail_request(stage_id, exc, availability="unavailable")
        raise


def install_workbench(project: str | Path, destination: str) -> Path:
    """Copy the bundled local-only workbench to one explicit project path."""
    root = Path(project).resolve()
    target = contained(root, destination)
    raw = root / destination
    if raw.is_symlink() or target.is_symlink(): raise IntegrationError("workbench destination must not be a symlink")
    state_dir = (root / ".visual-design").resolve()
    if target == state_dir or state_dir in target.parents: raise IntegrationError("runtime state paths are reserved")
    source = Path(__file__).with_name("assets") / "workbench.html"
    if not source.is_file(): raise IntegrationError("bundled workbench is missing")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".workbench-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream, source.open("rb") as input_stream:
            shutil.copyfileobj(input_stream, stream)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    return target


def compare(root: str | Path, evidence: Iterable[Mapping[str, Any]], manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Require two current, manifest-matched baseline/candidate evidence records."""
    if not isinstance(manifest, Mapping): raise IntegrationError("comparison manifest must be an object")
    requested = dict(manifest, comparison=True)
    matched = compare_manifest(evidence, requested)
    if len(matched) != 2: raise IntegrationError("comparison requires exactly one matched baseline and candidate evidence")
    roles = [item.get("comparison_role") for item in matched]
    if roles.count("baseline") != 1 or roles.count("candidate") != 1:
        raise IntegrationError("comparison requires exactly identified baseline and candidate evidence")
    by_role = {item.get("comparison_role"): item for item in matched}
    baseline, candidate = by_role["baseline"], by_role["candidate"]
    if baseline.get("artifact") == candidate.get("artifact"):
        raise IntegrationError("comparison baseline and candidate artifacts must differ")
    results = [verify_evidence(root, item) for item in (baseline, candidate)]
    if any(result["status"] != "passed" for result in results):
        raise IntegrationError("comparison evidence is stale, uninspected, or invalid")
    return {"status": "passed", "baseline": baseline["id"], "candidate": candidate["id"],
            "manifest": requested}


_OPAQUE_SESSION_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")


def _closeout_identity(runtime: Runtime, session_key: str | None, host_session_id: str | None) -> dict[str, str]:
    if session_key is not None and host_session_id is not None:
        raise IntegrationError("provide either an opaque session key or a host session id")
    if session_key is not None:
        if not isinstance(session_key, str) or not _OPAQUE_SESSION_KEY.fullmatch(session_key):
            raise IntegrationError("session key must be an opaque identifier")
        return {"session_key": session_key, "dedupe_scope": "host_session_key"}
    if host_session_id is not None:
        if not isinstance(host_session_id, str) or not host_session_id.strip() or len(host_session_id) > 512:
            raise IntegrationError("host session id must be bounded non-empty text")
        digest = hashlib.sha256(host_session_id.encode("utf-8")).hexdigest()[:24]
        return {"session_key": "host-" + digest, "dedupe_scope": "hashed_host_session_id"}
    # Codex Desktop supplies this opaque host-session id in this runtime. It is
    # hashed before being persisted or sent to the feedback helper.
    codex_session = os.environ.get("CODEX_SESSION_ID")
    if isinstance(codex_session, str) and codex_session.strip() and len(codex_session) <= 512:
        digest = hashlib.sha256(codex_session.encode("utf-8")).hexdigest()[:24]
        return {"session_key": "codex-" + digest, "dedupe_scope": "hashed_codex_session_id"}
    # A run is not asserted to be a user conversation. This fallback only
    # deduplicates the local run identity and advertises its weaker scope.
    digest = hashlib.sha256(str(runtime.root).encode("utf-8")).hexdigest()[:24]
    return {"session_key": "run-" + digest, "dedupe_scope": "run_identity_unknown"}


def _artifact_gate_result(runtime: Runtime, state: Mapping[str, Any], evidence: Iterable[Mapping[str, Any]], required: Any) -> dict[str, Any]:
    if not state.get("stages") or any(stage.get("status") != "passed" for stage in state["stages"]):
        return {"artifact_status": "blocked", "reason": "all runtime stages must be fresh and passed"}
    if not isinstance(required, Mapping):
        return {"artifact_status": "blocked", "reason": "finish requirements must be an object"}
    selected = required.get("selected_media")
    selected_names = set(selected) if isinstance(selected, list) else set(selected) if isinstance(selected, Mapping) else set()
    intent_media = set(state["intent"]["media"])
    if not intent_media <= selected_names:
        return {"artifact_status": "blocked", "reason": "selected_media must include every intent medium",
                "missing_media": sorted(intent_media - selected_names)}
    evidence_records = list(evidence)
    try:
        evidence_result = gate(runtime.project, evidence_records, required=dict(required))
    except Exception as exc:
        return {"artifact_status": "blocked", "reason": "selected-media evidence gate did not pass",
                "evidence_error": str(exc)}
    if evidence_result.get("status") != "passed":
        return {"artifact_status": "blocked", "reason": "selected-media evidence gate did not pass",
                "evidence": evidence_result}
    package_ref = required.get("campaign_package")
    package_required = len(intent_media) > 1 or package_ref is not None
    if package_required and (not isinstance(package_ref, str) or not package_ref.strip()):
        return {"artifact_status": "blocked", "reason": "campaign_package is required for multi-medium intent"}
    if isinstance(package_ref, str):
        try:
            package_path = safe_path(runtime.project, package_ref)
            raw = runtime.project / package_ref
            if raw.is_symlink() or package_path.is_symlink() or not package_path.is_file():
                raise IntegrationError("campaign package must be a regular non-symlink project file")
            package = json.loads(package_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError, IntegrationError) as exc:
            return {"artifact_status": "blocked", "reason": "campaign package is unreadable", "campaign_error": str(exc)}
        package_result = verify_campaign_package(runtime.project, package, evidence_records, sorted(intent_media))
        if package_result.get("status") != "passed":
            return {"artifact_status": "blocked", "reason": "campaign package gate did not pass", "campaign_package": package_result}
        return {"artifact_status": "passed", "evidence": evidence_result, "campaign_package": package_result}
    return {"artifact_status": "passed", "evidence": evidence_result}


def finish(runtime: Runtime, evidence: Iterable[Mapping[str, Any]], *, required: Mapping[str, Any],
           reflection_file: str | None = None, feedback_config: str | None = None,
           session_key: str | None = None, host_session_id: str | None = None,
           runner=subprocess.run) -> dict[str, Any]:
    """Evaluate artifact proof and independently request/finalize session reflection."""
    state = runtime.status()
    artifact = _artifact_gate_result(runtime, state, evidence, required)
    telemetry = _closeout_telemetry(state)
    identity = _closeout_identity(runtime, session_key, host_session_id)
    if reflection_file is None:
        return {"status": "blocked", **artifact, "feedback_transport_status": "required",
                "reflection_reason": "bounded closeout reflection is required",
                "closeout_request": {**identity, "summary": "Sanitized session reflection",
            "required_fields": ["summary", "outcome", "next_experiment"], "telemetry": telemetry}}
    reflection = project_path(runtime.project, reflection_file)
    if not reflection.is_file(): raise IntegrationError("reflection file is missing")
    try:
        reflection_data = json.loads(reflection.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IntegrationError("reflection file must be valid JSON") from exc
    if not isinstance(reflection_data, Mapping) or reflection_data.get("session_key") != identity["session_key"]:
        raise IntegrationError("reflection session key does not match the closeout identity")
    sanitized = _reflection_with_telemetry(reflection_data, telemetry)
    temporary = runtime.root / f".closeout-{hashlib.sha256(reflection.name.encode()).hexdigest()[:16]}.json"
    if temporary.exists() or temporary.is_symlink(): raise IntegrationError("closeout reflection temporary path already exists")
    write_atomic(temporary, sanitized)
    script = Path(__file__).parents[1] / "scripts" / "session_feedback.py"
    argv = [sys.executable, str(script), "finalize", str(temporary)]
    if feedback_config is not None: argv.extend(["--config", str(Path(feedback_config).resolve())])
    try:
        result = runner(argv, capture_output=True, text=True, check=False, timeout=30)
    except (subprocess.TimeoutExpired, OSError):
        result = None
    finally:
        if temporary.exists(): temporary.unlink()
    if result is None:
        return {"status": "blocked", **artifact, "feedback_transport_status": "failed",
                "feedback_reason": "feedback finalization timed out", "telemetry": telemetry,
                "closeout_identity": identity}
    if result.returncode != 0:
        return {"status": "blocked", **artifact, "feedback_transport_status": "failed",
                "feedback_reason": "feedback finalization failed", "feedback": result.stderr.strip()[:500], "telemetry": telemetry,
                "closeout_identity": identity}
    return {"status": "passed" if artifact["artifact_status"] == "passed" else "blocked", **artifact,
            "feedback_transport_status": "finalized", "telemetry": telemetry, "closeout_identity": identity,
            "feedback": {"status": "finalized", "receipt": result.stdout.strip()[:500]}}


def _finalized_attempts(state: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Read archival and current receipts once each; cached reuse never adds work."""
    records: dict[str, Mapping[str, Any]] = {}
    for receipt in list((state.get("attempt_history") or {}).values()) + list((state.get("receipts") or {}).values()):
        if not isinstance(receipt, Mapping) or receipt.get("status") not in {"passed", "failed", "blocked"}:
            continue
        try:
            key = Runtime._attempt_key(receipt)
        except ValueError:
            continue
        existing = records.get(key)
        if existing is None: records[key] = receipt
        elif dict(existing) != dict(receipt):
            raise IntegrationError("finalized attempt history is inconsistent")
    return [records[key] for key in sorted(records)]


def _closeout_telemetry(state: Mapping[str, Any]) -> dict[str, Any]:
    """Aggregate only finalized receipts; incomplete measurements remain partial/unknown."""
    attempts = _finalized_attempts(state)
    models: set[str] = set(); availability: set[str] = set(); model_rows: list[Mapping[str, Any]] = []
    elapsed_values: list[float] = []; elapsed_missing = 0
    deterministic_by_stage: dict[str, int] = {}; model_by_stage: dict[str, int] = {}
    for receipt in attempts:
        is_model = receipt.get("tool") in {"host", "ollama"} or isinstance(receipt.get("request"), Mapping)
        stage_id = receipt.get("stage_id") if isinstance(receipt.get("stage_id"), str) else "unknown"
        if is_model:
            model_rows.append(receipt); model_by_stage[stage_id] = model_by_stage.get(stage_id, 0) + 1
            usage = receipt.get("usage")
            if not isinstance(usage, Mapping):
                state_name = receipt.get("availability", {}).get("status") if isinstance(receipt.get("availability"), Mapping) else "unavailable"
                availability.add(state_name if state_name in {"known", "unknown", "unavailable"} else "unknown")
            else:
                state_name = usage.get("status")
                availability.add(state_name if state_name in {"known", "unknown", "unavailable"} else "unknown")
                actual = usage.get("actual_model")
                if isinstance(actual, str) and actual: models.add(actual)
            model = receipt.get("model")
            if isinstance(model, str) and model: models.add(model)
        else:
            deterministic_by_stage[stage_id] = deterministic_by_stage.get(stage_id, 0) + 1
        elapsed = receipt.get("timing", {}).get("elapsed_seconds") if isinstance(receipt.get("timing"), Mapping) else None
        if isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) and elapsed >= 0:
            elapsed_values.append(float(elapsed))
        else:
            elapsed_missing += 1
    counts: dict[str, int] = {}; completeness: dict[str, str] = {}
    for key in ("input_tokens", "output_tokens", "total_tokens"):
        values = [row.get("usage", {}).get(key) if isinstance(row.get("usage"), Mapping) else None for row in model_rows]
        known = [value for value in values if type(value) is int and value >= 0]
        if not values: continue
        if len(known) == len(values): completeness[key] = "complete"; counts[key] = sum(known)
        elif known: completeness[key] = "partial"; counts[key] = sum(known)
        else: completeness[key] = "unknown"
    elapsed_status = "complete" if attempts and not elapsed_missing else ("partial" if elapsed_values else "unknown")
    execution = {"finalized_attempts": len(attempts), "deterministic_actions": sum(deterministic_by_stage.values()),
                 "deterministic_retries": sum(max(0, count - 1) for count in deterministic_by_stage.values()),
                 "model_calls": len(model_rows), "model_retries": sum(max(0, count - 1) for count in model_by_stage.values())}
    return {"actual_models": sorted(models), "usage_availability": sorted(availability) or ["unavailable"],
            "counts": counts, "count_completeness": completeness,
            "elapsed_seconds": sum(elapsed_values) if elapsed_values else None, "elapsed_availability": elapsed_status,
            "execution": execution}


def _reflection_with_telemetry(reflection: Mapping[str, Any], telemetry: Mapping[str, Any]) -> dict[str, Any]:
    """Merge scalar, authoritative aggregates without copying receipts, prompts, or paths."""
    try:
        copy = json.loads(json.dumps(dict(reflection), ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise IntegrationError("reflection data must be finite JSON") from exc
    if not isinstance(copy.get("operations"), Mapping) or not isinstance(copy.get("model_usage"), Mapping):
        raise IntegrationError("reflection operations and model_usage must be objects")
    execution = telemetry.get("execution", {})
    operations = dict(copy["operations"])
    for name in ("finalized_attempts", "deterministic_actions", "deterministic_retries", "model_calls", "model_retries"):
        operations["runtime_" + name] = execution.get(name, 0)
    operations["runtime_elapsed_availability"] = telemetry.get("elapsed_availability", "unknown")
    if telemetry.get("elapsed_seconds") is not None: operations["runtime_elapsed_seconds"] = telemetry["elapsed_seconds"]
    usage = dict(copy["model_usage"])
    usage["runtime_actual_models"] = ",".join(telemetry.get("actual_models", [])) or "unknown"
    usage["runtime_usage_availability"] = ",".join(telemetry.get("usage_availability", [])) or "unknown"
    for name, value in telemetry.get("counts", {}).items():
        usage["runtime_" + name] = value
    for name, value in telemetry.get("count_completeness", {}).items():
        usage["runtime_" + name + "_availability"] = value
    copy["operations"] = operations; copy["model_usage"] = usage
    return copy
