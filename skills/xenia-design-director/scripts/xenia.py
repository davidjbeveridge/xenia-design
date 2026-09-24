#!/usr/bin/env python3
"""Small CLI for the local Xenia runtime."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, tempfile
from pathlib import Path

RUNTIME_ROOT = Path(__file__).resolve().parents[1]
if str(RUNTIME_ROOT) not in sys.path: sys.path.insert(0, str(RUNTIME_ROOT))
from runtime.engine import Runtime
from runtime.actions import adapter_capabilities, register_runtime_actions
from runtime.integration import compare, finish, install_workbench, run_local
from runtime.contracts import migrate_legacy
from runtime.packets import build_context_packet, installed_tokenizer
from runtime.generation import accept_generation, request_generation

def _adapter_config(path: str | None):
    if path is None: return None
    try: value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise ValueError("cannot read adapter configuration") from exc
    if not isinstance(value, dict): raise ValueError("adapter configuration must be a JSON object")
    return value


def _runtime(args):
    config = _adapter_config(args.adapter_config)
    runtime = Runtime(args.project, args.run_id)
    runtime.adapter_config = register_runtime_actions(runtime, config)
    return runtime


def _human(value):
    if not isinstance(value, dict): return str(value)
    lines = []
    for key in sorted(value):
        item = value[key]
        if isinstance(item, (dict, list)):
            lines.append(f"{key}: {json.dumps(item, sort_keys=True, ensure_ascii=False)}")
        else: lines.append(f"{key}: {item}")
    return "\n".join(lines)


def _owned_project_path(project: str, name: str, *, target: bool = False) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("migration paths must be non-empty project-relative paths")
    root = Path(project).resolve(); raw = root / name
    probe = raw if not target else raw.parent
    while probe != root:
        if probe.is_symlink(): raise ValueError("migration paths must not traverse symlinks")
        probe = probe.parent
    resolved = raw.resolve()
    try: resolved.relative_to(root)
    except ValueError as exc: raise ValueError("migration paths must remain inside the project") from exc
    if target:
        migrations = (root / ".visual-design" / "migrations").resolve()
        if resolved == migrations or migrations not in resolved.parents:
            raise ValueError("migration receipts must be written under .visual-design/migrations")
        if raw.exists() or raw.is_symlink(): raise ValueError("migration receipt already exists; overwrite is forbidden")
    elif not resolved.is_file() or raw.is_symlink():
        raise ValueError("legacy source must be a regular project file")
    return resolved


def _write_new_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".migration-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        if path.exists() or path.is_symlink(): raise ValueError("migration receipt already exists; overwrite is forbidden")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def _new_project_file(project: str, name: str) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("packet output must be a non-empty project-relative path")
    root = Path(project).resolve(); raw = root / name
    probe = raw.parent
    while probe != root:
        if probe.is_symlink(): raise ValueError("packet output must not traverse symlinks")
        probe = probe.parent
    resolved = raw.resolve()
    try: resolved.relative_to(root)
    except ValueError as exc: raise ValueError("packet output must remain inside the project") from exc
    if raw.exists() or raw.is_symlink(): raise ValueError("packet output already exists; overwrite is forbidden")
    return resolved


def _packet_spec(path: str) -> dict:
    try: value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise ValueError("cannot read packet specification") from exc
    allowed = {"objective", "files", "constraints", "output_contract", "checks", "byte_budget", "quality_authorization"}
    if not isinstance(value, dict) or set(value) - allowed:
        raise ValueError("packet specification has unknown fields or is not an object")
    required = {"objective", "files", "constraints", "output_contract", "checks"}
    if not required <= set(value): raise ValueError("packet specification is missing required fields")
    return value


def _json_input(path: str, label: str):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise ValueError(f"cannot read {label} JSON") from exc

def main(argv=None):
    parser = argparse.ArgumentParser(prog="xenia")
    parser.add_argument("--project", default="."); parser.add_argument("--run-id", default="default"); parser.add_argument("--json", action="store_true")
    parser.add_argument("--adapter-config", help="JSON file with the allowlisted deterministic adapter configuration")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init"); init.add_argument("file")
    for name in ("doctor", "status", "next", "resume"): sub.add_parser(name)
    exe = sub.add_parser("execute"); exe.add_argument("stage_id"); exe.add_argument("action"); exe.add_argument("parameters")
    routing_tasks = ("bounded coding", "coding", "implementation", "judgment", "architecture", "review", "frontier", "art-direction", "visual-critique", "design-diagnosis")
    request = sub.add_parser("request"); request.add_argument("stage_id"); request.add_argument("packet_file")
    request.add_argument("--model", required=True); request.add_argument("--effort", default="low")
    request.add_argument("--max-output-tokens", type=int, default=2048); request.add_argument("--max-output-bytes", type=int, default=16384)
    request.add_argument("--failure-record")
    request.add_argument("--response-format-file")
    request.add_argument("--routing-task", choices=routing_tasks, default="bounded coding")
    accept = sub.add_parser("accept"); accept.add_argument("stage_id"); accept.add_argument("result_file")
    local = sub.add_parser("local"); local.add_argument("stage_id"); local.add_argument("packet_file"); local.add_argument("--model", required=True); local.add_argument("--effort", default="low")
    local.add_argument("--max-output-tokens", type=int, default=2048); local.add_argument("--max-output-bytes", type=int, default=16384); local.add_argument("--failure-record")
    local.add_argument("--response-format-file")
    local.add_argument("--timeout-seconds", type=float, help="bounded local Ollama HTTP deadline (maximum 60 and the stage's remaining budget)")
    local.add_argument("--artifact-mode", choices=("typed", "content"), default="typed")
    local.add_argument("--routing-task", choices=routing_tasks, default="bounded coding")
    packet = sub.add_parser("packet", help="build one bounded, hash-indexed context packet from a JSON specification")
    packet.add_argument("spec_file"); packet.add_argument("output")
    packet.add_argument("--tokenizer", choices=("auto", "none"), default="auto",
                        help="use only an installed tokenizer; absent capability remains unavailable")
    generation_request = sub.add_parser("generation-request", help="persist one host media request without provider dispatch")
    generation_request.add_argument("stage_id"); generation_request.add_argument("spec_file"); generation_request.add_argument("capability_file")
    generation_accept = sub.add_parser("generation-accept", help="accept one host-created generated media output")
    generation_accept.add_argument("stage_id"); generation_accept.add_argument("response_file")
    workbench = sub.add_parser("workbench"); workbench.add_argument("destination"); workbench.add_argument("--print-path", action="store_true")
    compare_parser = sub.add_parser("compare"); compare_parser.add_argument("evidence_file"); compare_parser.add_argument("manifest_file")
    contact_parser = sub.add_parser("contact-sheet"); contact_parser.add_argument("evidence_file"); contact_parser.add_argument("manifest_file"); contact_parser.add_argument("output")
    finish_parser = sub.add_parser("finish"); finish_parser.add_argument("evidence_file"); finish_parser.add_argument("required_file")
    finish_parser.add_argument("--reflection-file"); finish_parser.add_argument("--feedback-config")
    finish_parser.add_argument("--session-key"); finish_parser.add_argument("--host-session-id")
    legacy = sub.add_parser("import-legacy", help="preserve and hash-bind one reviewed legacy JSON record")
    legacy.add_argument("kind", choices=("Intent", "Stage", "Evidence", "ProviderState", "Runbook", "Experiment", "Critic"))
    legacy.add_argument("source"); legacy.add_argument("output")
    sub.add_parser("verify")
    args = parser.parse_args(argv)
    try:
        runtime = _runtime(args)
        if args.command == "init":
            doc = json.loads(Path(args.file).read_text()); result = runtime.init(doc["intent"], doc["stages"]); ok = True
        elif args.command == "doctor":
            result = {"ok": True, "python": {"version": sys.version.split()[0], "executable": sys.executable},
                      "actions": sorted(runtime.actions), "checks": sorted(runtime.checks),
                      "adapters": adapter_capabilities(runtime.adapter_config)}; ok = True
        elif args.command == "status": result = runtime.status(); ok = True
        elif args.command == "next": result = runtime.next(); ok = True
        elif args.command == "resume": result = runtime.resume(); ok = True
        elif args.command == "execute": result = runtime.execute(args.stage_id, args.action, json.loads(args.parameters)); ok = True
        elif args.command == "request":
            packet = json.loads(Path(args.packet_file).read_text(encoding="utf-8"))
            response_format = json.loads(Path(args.response_format_file).read_text(encoding="utf-8")) if args.response_format_file else None
            result = runtime.request(args.stage_id, packet, model=args.model, effort=args.effort,
                                     max_output_tokens=args.max_output_tokens, max_output_bytes=args.max_output_bytes,
                                     failure_record=args.failure_record, response_format=response_format,
                                     routing_task=args.routing_task); ok = True
        elif args.command == "accept":
            response = json.loads(Path(args.result_file).read_text(encoding="utf-8"))
            result = runtime.accept(args.stage_id, response); ok = True
        elif args.command == "local":
            packet = json.loads(Path(args.packet_file).read_text(encoding="utf-8"))
            response_format = json.loads(Path(args.response_format_file).read_text(encoding="utf-8")) if args.response_format_file else None
            result = run_local(runtime, args.stage_id, packet, model=args.model, effort=args.effort,
                               max_output_tokens=args.max_output_tokens, max_output_bytes=args.max_output_bytes,
                               failure_record=args.failure_record, response_format=response_format,
                               timeout_seconds=args.timeout_seconds, artifact_mode=args.artifact_mode,
                               routing_task=args.routing_task); ok = True
        elif args.command == "packet":
            spec = _packet_spec(args.spec_file)
            tokenizer = installed_tokenizer() if args.tokenizer == "auto" else None
            count = tokenizer[0] if tokenizer else None
            result = build_context_packet(args.project, spec["files"], spec["objective"], spec["constraints"],
                                          spec["output_contract"], spec["checks"],
                                          byte_budget=spec.get("byte_budget", 64_000), tokenizer=count,
                                          tokenizer_name=tokenizer[1] if tokenizer else None,
                                          quality_authorization=spec.get("quality_authorization"))
            output = _new_project_file(args.project, args.output)
            _write_new_json(output, result)
            result = {"status": "created", "packet": output.relative_to(Path(args.project).resolve()).as_posix(),
                      "packet_hash": result["packet_hash"], "budgets": result["budgets"]}; ok = True
        elif args.command == "generation-request":
            result = request_generation(runtime, args.stage_id, _json_input(args.spec_file, "generation spec"),
                                        _json_input(args.capability_file, "generation capability")); ok = True
        elif args.command == "generation-accept":
            result = accept_generation(runtime, args.stage_id, _json_input(args.response_file, "generation response")); ok = True
        elif args.command == "workbench":
            result = {"path": str(install_workbench(args.project, args.destination))}; ok = True
        elif args.command == "compare":
            evidence = json.loads(Path(args.evidence_file).read_text(encoding="utf-8"))
            manifest = json.loads(Path(args.manifest_file).read_text(encoding="utf-8"))
            result = compare(args.project, evidence, manifest); ok = result["status"] == "passed"
        elif args.command == "contact-sheet":
            from runtime.contact_sheet import create_contact_sheet
            evidence_path, manifest_path = Path(args.evidence_file), Path(args.manifest_file)
            if evidence_path.is_symlink() or manifest_path.is_symlink(): raise ValueError("contact sheet input files must not be symlinks")
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(evidence, list): raise ValueError("contact sheet evidence must be a JSON array")
            result = create_contact_sheet(args.project, evidence, manifest, args.output); ok = True
        elif args.command == "finish":
            evidence = json.loads(Path(args.evidence_file).read_text(encoding="utf-8"))
            required = json.loads(Path(args.required_file).read_text(encoding="utf-8"))
            result = finish(runtime, evidence, required=required, reflection_file=args.reflection_file,
                            feedback_config=args.feedback_config, session_key=args.session_key,
                            host_session_id=args.host_session_id); ok = result["status"] == "passed"
        elif args.command == "import-legacy":
            source = _owned_project_path(args.project, args.source)
            output = _owned_project_path(args.project, args.output, target=True)
            raw = source.read_bytes()
            try: legacy_record = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc: raise ValueError("legacy source must be a JSON object") from exc
            result = migrate_legacy(args.kind, legacy_record, source_hash=hashlib.sha256(raw).hexdigest())
            result["source"] = source.relative_to(Path(args.project).resolve()).as_posix()
            _write_new_json(output, result)
            result = {"status": "imported", "receipt": output.relative_to(Path(args.project).resolve()).as_posix(),
                      "source_hash": result["source_hash"], "migration_status": result["migration_status"],
                      "conversion_warnings": result["conversion_warnings"], "proof_status": result["proof_status"]}
            ok = True
        else:
            result = runtime.status(); ok = bool(result.get("stages")) and all(s["status"] == "passed" for s in result["stages"])
        if args.command == "workbench" and args.print_path: print(result["path"])
        elif args.json: print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        else: print(_human(result))
        return 0 if ok else 1
    except Exception as exc:
        if "args" in locals() and args.json: print(json.dumps({"error": str(exc), "ok": False}, sort_keys=True, separators=(",", ":")))
        else: print("error: " + str(exc))
        return 2

if __name__ == "__main__": raise SystemExit(main())
