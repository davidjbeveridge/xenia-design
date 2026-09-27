"""Durable single-host execution for registered actions and bounded model replies."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
from typing import Callable, Mapping

from .contracts import canonical_hash, validate
from .packets import AdapterError, HostAdapter, choose_route, packet_hash

VERSION = 1
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")


def write_atomic(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush(); os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        if os.path.exists(name): os.unlink(name)


def contained(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("artifact path must be nonempty and project-relative")
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()): raise ValueError("artifact path escapes project")
    return path


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""): digest.update(block)
    return digest.hexdigest()


class Action:
    def __init__(self, name: str, execute: Callable, *, revision: str,
                 remote: bool = False, reconcile: Callable | None = None,
                 closure: tuple[str | Path, ...] = (), provenance: Mapping | None = None):
        self.name, self.execute, self.revision = name, execute, revision
        self.remote, self.reconcile = remote, reconcile
        self.closure = tuple(Path(path).resolve() for path in closure)
        self.provenance = dict(provenance or {})


class Runtime:
    def __init__(self, project: str | Path, run_id: str):
        if not SAFE_ID.fullmatch(run_id): raise ValueError("invalid run id")
        self.project = Path(project).resolve()
        self.root = contained(self.project, f".visual-design/runs/{run_id}")
        self.path = self.root / "state.json"
        self.actions: dict[str, Action] = {}
        self.checks: dict[str, Callable[[Path, dict], None]] = {}
        self._file_hash_cache: dict[Path, tuple[tuple[int, int, int], str]] = {}

    def register(self, action: Action) -> None:
        if not SAFE_ID.fullmatch(action.name) or action.name in self.actions:
            raise ValueError("invalid or duplicate action")
        self.actions[action.name] = action

    def register_check(self, name: str, verify: Callable[[Path, dict], None]) -> None:
        if not SAFE_ID.fullmatch(name) or name in self.checks: raise ValueError("invalid or duplicate check")
        self.checks[name] = verify

    @contextlib.contextmanager
    def lock(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / ".lock").open("a+", encoding="utf-8") as stream:
            try: fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError: raise ValueError("run is already executing on this host") from None
            try: yield
            finally: fcntl.flock(stream, fcntl.LOCK_UN)

    def _validate_state(self, state: object) -> dict:
        if not isinstance(state, dict) or state.get("schema_version") != VERSION:
            raise ValueError("invalid persisted runtime state")
        if not isinstance(state.get("receipts"), dict) or not isinstance(state.get("processes"), dict) or not isinstance(state.get("attempt_history", {}), dict):
            raise ValueError("invalid persisted runtime state")
        validate("Intent", state.get("intent"))
        stages = state.get("stages")
        if not isinstance(stages, list): raise ValueError("invalid persisted runtime stages")
        ids = set()
        for stage in stages:
            validate("Stage", stage)
            if stage["id"] in ids: raise ValueError("duplicate persisted stage ids")
            ids.add(stage["id"])
        if any(not set(stage["deps"]) <= ids for stage in stages): raise ValueError("unknown persisted stage dependency")
        for stage_id, receipt in state["receipts"].items():
            if stage_id not in ids or not isinstance(receipt, dict): raise ValueError("invalid persisted receipt")
            validate("Receipt", receipt)
            if receipt["stage_id"] != stage_id: raise ValueError("receipt stage correlation mismatch")
        for key, receipt in state.get("attempt_history", {}).items():
            if not isinstance(key, str) or not isinstance(receipt, dict): raise ValueError("invalid finalized attempt history")
            validate("Receipt", receipt)
            if receipt["status"] not in {"passed", "failed", "blocked"}:
                raise ValueError("attempt history must contain finalized receipts")
            if key != self._attempt_key(receipt): raise ValueError("attempt history correlation mismatch")
        return state

    def read(self) -> dict:
        try: value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc: raise ValueError(f"cannot read runtime state: {exc}") from exc
        return self._validate_state(value)

    def _validate_artifacts(self, stage: dict) -> None:
        inputs = [contained(self.project, name) for name in stage["inputs"]]
        outputs = [contained(self.project, name) for name in stage["outputs"]]
        state_root = self.root.resolve()
        if any(path == state_root or state_root in path.parents for path in outputs):
            raise ValueError("runtime state paths are reserved")
        if len(set(outputs)) != len(outputs) or set(inputs) & set(outputs):
            raise ValueError("stage output aliases an input or another output")
        # A pre-existing output symlink can turn an otherwise valid relative
        # output into an input overwrite. Never write through it.
        for name, path in zip(stage["outputs"], outputs):
            raw = self.project / name
            probe = raw
            while probe != self.project:
                if probe.is_symlink(): raise ValueError("stage output must not traverse a symlink")
                probe = probe.parent

    def _output_bases(self, stage: dict) -> dict[str, str | None]:
        """Capture declared output bytes before a model call for compare-and-write."""
        bases: dict[str, str | None] = {}
        for name in stage["outputs"]:
            path = contained(self.project, name)
            if path.exists() and not path.is_file(): raise ValueError("declared output must be a regular file or absent")
            bases[name] = file_hash(path) if path.exists() else None
        return bases

    def init(self, intent: dict, stages: list[dict]) -> dict:
        validate("Intent", intent)
        ids: set[str] = set()
        for stage in stages:
            validate("Stage", stage)
            if stage["status"] not in {"pending", "ready"}: raise ValueError("new stages must start pending or ready")
            if stage["id"] in ids: raise ValueError("duplicate stage ids")
            ids.add(stage["id"]); self._validate_artifacts(stage)
        pending = {stage["id"]: set(stage["deps"]) for stage in stages}
        if any(not deps <= ids for deps in pending.values()): raise ValueError("unknown stage dependency")
        visited: set[str] = set()
        while pending:
            ready = {key for key, deps in pending.items() if deps <= visited}
            if not ready: raise ValueError("cyclic stage dependencies")
            visited.update(ready); pending = {key: deps for key, deps in pending.items() if key not in ready}
        with self.lock():
            if self.path.exists(): raise ValueError("run already exists; use resume")
            state = {"schema_version": VERSION, "intent": intent, "stages": stages, "receipts": {},
                     "attempt_history": {}, "processes": {}, "created_at": time.time()}
            write_atomic(self.path, state)
            return state

    def _hashes(self, paths: list[str]) -> dict[str, str]:
        return {name: file_hash(contained(self.project, name)) for name in paths}

    def _cached_file_hash(self, path: Path) -> str:
        """Hash the bounded action closure only when its stat identity changes."""
        path = path.resolve()
        stat = path.stat()
        token = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
        cached = self._file_hash_cache.get(path)
        if cached is None or cached[0] != token:
            cached = (token, file_hash(path)); self._file_hash_cache[path] = cached
        return cached[1]

    def _action_provenance(self, action: Action | None) -> dict:
        if action is None: return {"revision": None, "closure": {}, "configuration": {}}
        closure = {str(path): self._cached_file_hash(path) for path in action.closure}
        return {"revision": action.revision, "closure": closure, "configuration": action.provenance}

    def _fingerprint(self, state: dict, stage: dict, action: Action | None, parameters: dict) -> str:
        return canonical_hash({"engine": file_hash(Path(__file__)), "intent": state["intent"],
                               "stage": {k: v for k, v in stage.items() if k != "status"},
                               "action": self._action_provenance(action), "parameters": parameters,
                               "inputs": self._hashes(stage["inputs"]),
                               "dependencies": {d: state["receipts"].get(d) for d in stage["deps"]}})

    def _process_token(self, pid: int) -> str | None:
        if type(pid) is not int or pid <= 0: return None
        try:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "lstart="], capture_output=True,
                                    text=True, check=False, timeout=2)
        except (OSError, subprocess.TimeoutExpired): return None
        started = result.stdout.strip()
        return hashlib.sha256(f"{socket.gethostname()}:{pid}:{started}".encode()).hexdigest() if result.returncode == 0 and started else None

    def _process_record(self, kind: str) -> dict:
        pid = os.getpid(); token = self._process_token(pid)
        if token is None: raise ValueError("cannot establish local process identity")
        return {"pid": pid, "host": socket.gethostname(), "start_token": token,
                "started_at": time.time(), "kind": kind}

    def _process_live(self, record: object) -> bool:
        if not isinstance(record, dict) or record.get("host") != socket.gethostname(): return False
        pid, token = record.get("pid"), record.get("start_token")
        if type(pid) is not int or not isinstance(token, str): return False
        try: os.kill(pid, 0)
        except OSError: return False
        return self._process_token(pid) == token

    def begin_local_process(self, stage_id: str) -> dict:
        """Record the local caller around one model HTTP call; locks remain authoritative."""
        with self.lock():
            state = self.read(); stage = self._stage(state, stage_id); receipt = state["receipts"].get(stage_id)
            if stage["status"] != "running" or not isinstance(receipt, dict) or "request" not in receipt:
                raise ValueError("stage has no pending local model request")
            record = self._process_record("local-model-call")
            state["processes"][stage_id] = record; write_atomic(self.path, state)
            return record

    def _receipt(self, *, stage_id: str, packet_id: str, status: str, outputs: list[str], tool: str | None,
                 model: str | None, input_hash: str, output_hash: str, started: float, **extra) -> dict:
        receipt = {"schema_version": VERSION, "id": f"{stage_id}:{packet_id}", "packet_id": packet_id,
                   "stage_id": stage_id, "status": status, "outputs": outputs, "tool": tool, "model": model,
                   "availability": {"status": "unknown"}, "timing": {"started_at": started}, "usage": None,
                   "input_hash": input_hash, "output_hash": output_hash, **extra}
        validate("Receipt", receipt)
        return receipt

    @staticmethod
    def _attempt_key(receipt: Mapping) -> str:
        """Stable id for one finalized stage attempt, independent of the current receipt slot."""
        stage_id, attempt = receipt.get("stage_id"), receipt.get("attempts")
        correlation = receipt.get("request_packet_hash") or receipt.get("fingerprint") or receipt.get("packet_id")
        if not isinstance(stage_id, str) or type(attempt) is not int or attempt < 1 or not isinstance(correlation, str) or not correlation:
            raise ValueError("finalized attempt lacks stage/attempt correlation")
        return f"{stage_id}:{attempt}:{correlation}"

    def _finalize_attempt(self, state: dict, receipt: Mapping) -> None:
        """Append one immutable finalized receipt before it can be replaced."""
        if receipt.get("status") not in {"passed", "failed", "blocked"}: return
        snapshot = json.loads(json.dumps(dict(receipt), sort_keys=True, allow_nan=False))
        key = self._attempt_key(snapshot)
        history = state.setdefault("attempt_history", {})
        previous = history.get(key)
        if previous is not None and previous != snapshot:
            raise ValueError("finalized attempt history is immutable")
        history[key] = snapshot

    def _mark_stale(self, state: dict) -> dict:
        for stage in state["stages"]:
            receipt = state["receipts"].get(stage["id"])
            if stage["status"] != "passed": continue
            try:
                base_valid = bool(receipt and receipt.get("artifact_hashes") == self._hashes(stage["outputs"])
                                  and receipt["input_hash"] == canonical_hash(self._hashes(stage["inputs"]))
                                  and receipt.get("intent_hash") == canonical_hash(state["intent"])
                                  and receipt.get("engine_hash") == file_hash(Path(__file__)))
                if receipt.get("request"):
                    request = receipt["request"]
                    valid = base_valid and request.get("packet_hash") == receipt.get("request_packet_hash") \
                        and packet_hash(request.get("packet", {})) == receipt.get("request_packet_hash")
                else:
                    valid = base_valid and receipt.get("fingerprint") == self._fingerprint(
                        state, stage, self.actions.get(receipt.get("action")), receipt.get("parameters", {}))
                if not valid: stage["status"] = "stale"
            except (OSError, KeyError, TypeError): stage["status"] = "stale"
        changed = True
        while changed:
            changed = False; statuses = {stage["id"]: stage["status"] for stage in state["stages"]}
            for stage in state["stages"]:
                if stage["status"] == "passed" and any(statuses[d] != "passed" for d in stage["deps"]):
                    stage["status"] = "stale"; changed = True
        return state

    def status(self) -> dict:
        """Read-only view; it exposes staleness but never upgrades a receipt."""
        return self._mark_stale(self.read())

    def next(self) -> dict:
        state = self.status(); passed = {stage["id"] for stage in state["stages"] if stage["status"] == "passed"}
        ready = [stage for stage in state["stages"] if stage["status"] in {"pending", "ready", "stale", "failed"}
                 and set(stage["deps"]) <= passed]
        return {"ready": ready, "complete": bool(state["stages"]) and len(passed) == len(state["stages"])}

    def _stage(self, state: dict, stage_id: str) -> dict:
        stage = next((item for item in state["stages"] if item["id"] == stage_id), None)
        if not stage: raise ValueError("unknown stage")
        if any(next(x for x in state["stages"] if x["id"] == dep)["status"] != "passed" for dep in stage["deps"]):
            raise ValueError("dependencies are not passed")
        self._validate_artifacts(stage)
        return stage

    def _verify_checks(self, stage: dict) -> None:
        for name in stage["checks"]:
            verifier = self.checks.get(name)
            if verifier is None: raise ValueError(f"untrusted or unsupported stage check: {name}")
            for output in stage["outputs"]: verifier(contained(self.project, output), stage)

    def execute(self, stage_id: str, action_name: str, parameters: dict) -> dict:
        if action_name not in self.actions: raise ValueError("unregistered action; arbitrary shell is forbidden")
        if not isinstance(parameters, dict): raise ValueError("action parameters must be an object")
        action = self.actions[action_name]
        with self.lock():
            state = self._mark_stale(self.read()); stage = self._stage(state, stage_id)
            if stage["execution_class"] != "deterministic": raise ValueError("model stages require request and accept")
            fingerprint = self._fingerprint(state, stage, action, parameters); old = state["receipts"].get(stage_id)
            if stage["status"] == "passed" and old and old.get("fingerprint") == fingerprint: return old
            if old and old["status"] == "running" and old.get("remote"):
                if old.get("fingerprint") != fingerprint: raise ValueError("remote outcome belongs to older inputs; reconciliation refused")
                if not action.reconcile: raise ValueError("remote outcome uncertain; reconciliation required")
                result = action.reconcile(old)
                if result is None: raise ValueError("remote outcome still uncertain; no automatic retry")
                receipt = old
            else:
                self._finalize_attempt(state, old or {})
                attempts = (old or {}).get("attempts", 0) + 1
                if attempts > stage["budget"]["max_attempts"]: raise ValueError("stage attempt budget exhausted")
                started = time.time(); inputs = canonical_hash(self._hashes(stage["inputs"]))
                receipt = self._receipt(stage_id=stage_id, packet_id=f"action:{fingerprint}", status="running",
                                        outputs=stage["outputs"], tool=action_name, model=None, input_hash=inputs,
                                        output_hash=canonical_hash({}), started=started, action=action_name,
                                        fingerprint=fingerprint, parameters=parameters, remote=action.remote, attempts=attempts,
                                        intent_hash=canonical_hash(state["intent"]), engine_hash=file_hash(Path(__file__)))
                state["receipts"][stage_id] = receipt; stage["status"] = "running"
                state["processes"][stage_id] = self._process_record("synchronous-action"); write_atomic(self.path, state)
                try: result = action.execute(self.project, parameters, stage)
                except Exception as exc:
                    receipt["error"] = str(exc); receipt["status"] = "running" if action.remote else "failed"
                    stage["status"] = "blocked" if action.remote else "failed"; state["processes"].pop(stage_id, None)
                    self._finalize_attempt(state, receipt)
                    write_atomic(self.path, state); raise
            try:
                artifact_hashes = self._hashes(stage["outputs"]); self._verify_checks(stage)
                if not isinstance(result, dict) or result.get("trusted_action") not in {action_name, True}:
                    raise ValueError("registered action did not attest trusted execution")
                elapsed = time.time() - receipt["timing"]["started_at"]
                if elapsed > stage["budget"]["max_active_seconds"]: raise ValueError("stage active-time budget exceeded")
                receipt.update({"artifact_hashes": artifact_hashes, "output_hash": canonical_hash(artifact_hashes),
                                "result": result, "status": "passed", "timing": {"started_at": receipt["timing"]["started_at"], "elapsed_seconds": elapsed}})
                validate("Receipt", receipt); stage["status"] = "passed"
            except Exception as exc:
                receipt["status"] = "failed"; receipt["error"] = str(exc); stage["status"] = "failed"; raise
            finally:
                self._finalize_attempt(state, receipt)
                state["processes"].pop(stage_id, None); write_atomic(self.path, state)
            return receipt

    def request(self, stage_id: str, packet: Mapping, *, model: str, effort: str = "low",
                max_output_tokens: int = 2048, max_output_bytes: int = 16384,
                failure_record: str | None = None, response_format: Mapping | None = None,
                routing_task: str = "bounded coding") -> dict:
        if not isinstance(packet, Mapping): raise ValueError("model packet must be an object")
        with self.lock():
            state = self._mark_stale(self.read()); stage = self._stage(state, stage_id)
            if stage["execution_class"] not in {"host", "local"}: raise ValueError("only host or local stages accept model requests")
            old = state["receipts"].get(stage_id)
            if old and old["status"] == "running":
                if old.get("request_packet_hash") == packet_hash(packet): return old.get("request", old)
                raise ValueError("stage already has an immutable pending request")
            self._finalize_attempt(state, old or {})
            attempts = (old or {}).get("attempts", 0) + 1
            if attempts > stage["budget"]["max_attempts"]: raise ValueError("stage attempt budget exhausted")
            decision = choose_route(quality_authorization=packet.get("quality_authorization"), task=routing_task, requested_model=model, requested_effort=effort,
                                    frontier_failure=failure_record, execution_class=stage["execution_class"],
                                    host_tool=packet.get("kind") == "host-media-generation")
            request = HostAdapter().emit_request(packet, model=decision.requested_model, effort=decision.requested_effort, max_output_tokens=max_output_tokens,
                                                 max_output_bytes=max_output_bytes, failure_record=failure_record,
                                                 response_format=response_format)
            inputs = canonical_hash(self._hashes(stage["inputs"])); bases = self._output_bases(stage); started = time.time()
            receipt = self._receipt(stage_id=stage_id, packet_id=request.packet_hash, status="running", outputs=stage["outputs"],
                                    tool="host" if stage["execution_class"] == "host" else "ollama", model=None,
                                    input_hash=inputs, output_hash=canonical_hash({}), started=started, request_packet_hash=request.packet_hash,
                                    request_model=request.requested_model, request_effort=request.requested_effort,
                                    request={"packet": dict(request.packet), "packet_hash": request.packet_hash,
                                             "requested_model": request.requested_model, "requested_effort": request.requested_effort,
                                             "max_output_tokens": request.max_output_tokens, "max_output_bytes": request.max_output_bytes,
                                             "failure_record": request.failure_record,
                                             "response_format": request.response_format,
                                             "routing": decision.as_dict()},
                                    artifact_bases=bases,
                                    attempts=attempts, intent_hash=canonical_hash(state["intent"]), engine_hash=file_hash(Path(__file__)))
            receipt["routing"] = decision.as_dict()
            state["receipts"][stage_id] = receipt; stage["status"] = "running"; write_atomic(self.path, state)
            return receipt["request"]

    def accept(self, stage_id: str, response: Mapping) -> dict:
        with self.lock():
            state = self._mark_stale(self.read()); stage = self._stage(state, stage_id)
            receipt = state["receipts"].get(stage_id)
            if not receipt or receipt["status"] != "running" or "request" not in receipt:
                raise ValueError("stage has no pending model request")
            request_data = receipt["request"]
            request = HostAdapter().emit_request(request_data["packet"], model=request_data["requested_model"],
                                                 effort=request_data["requested_effort"], max_output_tokens=request_data["max_output_tokens"],
                                                 max_output_bytes=request_data["max_output_bytes"], failure_record=request_data.get("failure_record"),
                                                 response_format=request_data.get("response_format"))
            try:
                model_response = HostAdapter().accept_response(request, response)
                self._verify_checks(stage)
                artifacts = self._hashes(stage["outputs"]); elapsed = time.time() - receipt["timing"]["started_at"]
                if elapsed > stage["budget"]["max_active_seconds"]: raise ValueError("stage active-time budget exceeded")
                timing = {"started_at": receipt["timing"]["started_at"], "elapsed_seconds": elapsed}
                if model_response.latency_ms is not None:
                    timing["latency_ms"] = model_response.latency_ms
                receipt.update({"status": "passed", "model": model_response.telemetry.actual_model,
                                "availability": {"status": "known", "completed": True}, "usage": model_response.telemetry.as_dict(),
                                "artifact_hashes": artifacts, "output_hash": canonical_hash(artifacts),
                                "response_hash": canonical_hash(dict(response)), "response_text_hash": canonical_hash(model_response.text),
                                "timing": timing, "model_attempts": model_response.attempts})
                validate("Receipt", receipt); stage["status"] = "passed"
            except (AdapterError, ValueError, OSError) as exc:
                receipt["status"] = "failed"; receipt["error"] = str(exc); stage["status"] = "failed"; raise ValueError(str(exc)) from exc
            finally:
                self._finalize_attempt(state, receipt)
                state["processes"].pop(stage_id, None); write_atomic(self.path, state)
            return receipt

    def fail_request(self, stage_id: str, error: Exception | str, *, availability: str = "unavailable") -> dict:
        """Persist a model transport failure without treating it as an accepted response."""
        if availability not in {"unavailable", "unknown", "failed"}: raise ValueError("invalid availability state")
        with self.lock():
            state = self._mark_stale(self.read()); stage = self._stage(state, stage_id)
            receipt = state["receipts"].get(stage_id)
            if not receipt or receipt.get("status") != "running" or "request" not in receipt:
                raise ValueError("stage has no pending model request")
            elapsed = max(0.0, time.time() - receipt["timing"]["started_at"])
            receipt.update({"status": "failed", "error": str(error), "availability": {"status": availability},
                            "timing": {"started_at": receipt["timing"]["started_at"], "elapsed_seconds": elapsed}})
            validate("Receipt", receipt); stage["status"] = "failed"; self._finalize_attempt(state, receipt); state["processes"].pop(stage_id, None); write_atomic(self.path, state)
            return receipt

    def resume(self) -> dict:
        with self.lock():
            state = self._mark_stale(self.read())
            changed = False
            for stage in state["stages"]:
                if stage["status"] != "running": continue
                receipt = state["receipts"].get(stage["id"], {})
                process = state["processes"].get(stage["id"])
                if self._process_live(process):
                    continue
                # A model request may have reached a host after the local
                # process died. Leave it pending for explicit accept/fail or
                # host reconciliation; never infer a retry-safe outcome.
                if receipt.get("request"):
                    if process is not None: state["processes"].pop(stage["id"], None); changed = True
                    continue
                started = receipt.get("timing", {}).get("started_at", time.time())
                elapsed = max(0.0, time.time() - started); limit = stage["budget"]["max_active_seconds"]
                if elapsed > limit: receipt["error"] = "stage active-time budget exceeded while interrupted"
                stage["status"] = "blocked" if receipt.get("remote") else "failed"; receipt["status"] = stage["status"]
                self._finalize_attempt(state, receipt)
                state["processes"].pop(stage["id"], None); changed = True
            if changed: write_atomic(self.path, state)
            return state
