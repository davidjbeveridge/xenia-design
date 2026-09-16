import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.actions import register_default_actions
from runtime.engine import Runtime, file_hash
from runtime.evidence import register_evidence
from runtime.integration import IntegrationError, _closeout_telemetry, compare, finish, install_workbench, run_local
from runtime.packets import AdapterError, OllamaAdapter, packet_hash

INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


class Response:
    def __init__(self, data): self.data = data
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit=-1): return self.data if limit < 0 else self.data[:limit]


def stage(**overrides):
    value = {"schema_version": 1, "id": "s1", "deps": [], "inputs": [], "execution_class": "deterministic",
             "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": ["out.json"],
             "checks": ["json-valid"], "status": "ready"}
    value.update(overrides); return value


def packet():
    value = {"version": 1, "objective": "bounded", "constraints": [], "output_contract": {}, "checks": [], "snippets": [], "budgets": {}}
    value["packet_hash"] = packet_hash(value); return value


def content_packet():
    value = packet()
    value["output_contract"] = {"type": "object", "properties": {"summary": {"type": "string", "minLength": 1, "maxLength": 40}},
                                "required": ["summary"], "additionalProperties": False}
    value["packet_hash"] = packet_hash(value); return value


class RuntimeIntegrationTests(unittest.TestCase):
    def deterministic_run(self, root):
        runtime = Runtime(root, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage()])
        runtime.execute("s1", "write-json", {"output": "out.json", "value": {"ok": True}})
        return runtime

    def evidence_pair(self, root):
        root = Path(root); root.joinpath("source.html").write_text("<main>x</main>", encoding="utf-8")
        root.joinpath("baseline.png").write_bytes(b"baseline"); root.joinpath("candidate.png").write_bytes(b"candidate")
        common = {"medium": "web", "claim": "render", "renderer": "test", "inspection_status": "passed",
                  "manifest": {"viewport": "desktop", "page": "home", "state": "ready"}}
        baseline = register_evidence(root, source="source.html", artifact="baseline.png", **common)
        candidate = register_evidence(root, source="source.html", artifact="candidate.png", **common)
        return dict(baseline, comparison_role="baseline"), dict(candidate, comparison_role="candidate")

    def test_deterministic_run_evidence_compare_and_finish_requires_reflection(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); baseline, candidate = self.evidence_pair(tmp)
            comparison = compare(tmp, [baseline, candidate], {"viewport": "desktop", "page": "home", "state": "ready"})
            self.assertEqual(comparison["status"], "passed")
            result = finish(runtime, [candidate], required={"selected_media": ["web"]})
            self.assertEqual(result["status"], "blocked")
            self.assertIn("closeout_request", result)
            self.assertNotIn("feedback", result)

    def test_compare_and_finish_refuse_empty_uninspected_or_missing_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); baseline, candidate = self.evidence_pair(tmp)
            with self.assertRaisesRegex(IntegrationError, "baseline and candidate"):
                compare(tmp, [], {"viewport": "desktop"})
            uninspected = dict(candidate, inspection_status="uninspected")
            with self.assertRaisesRegex(IntegrationError, "stale, uninspected"):
                compare(tmp, [baseline, uninspected], {"viewport": "desktop", "page": "home", "state": "ready"})
            missing = finish(runtime, [candidate], required={"selected_media": ["video"]})
            self.assertEqual(missing["status"], "blocked")
            self.assertIn("selected_media", missing["reason"])

    def test_workbench_copy_is_explicit_and_never_opens_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = install_workbench(tmp, "tools/workbench.html")
            self.assertEqual(path, Path(tmp, "tools/workbench.html").resolve())
            self.assertIn("Local JSON editor", path.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(IntegrationError, "reserved"):
                install_workbench(tmp, ".visual-design/workbench.html")

    def test_cli_workbench_compare_and_blocked_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); baseline, candidate = self.evidence_pair(tmp)
            root = Path(tmp); evidence = root / "evidence.json"; manifest = root / "manifest.json"; required = root / "required.json"
            evidence.write_text(json.dumps([baseline, candidate]), encoding="utf-8")
            manifest.write_text(json.dumps({"viewport": "desktop", "page": "home", "state": "ready"}), encoding="utf-8")
            required.write_text(json.dumps({"selected_media": ["web"]}), encoding="utf-8")
            cli = [sys.executable, str(RUNTIME / "scripts" / "xenia.py"), "--project", tmp, "--run-id", "r1"]
            workbench = subprocess.run(cli + ["workbench", "local/workbench.html", "--print-path"], capture_output=True, text=True)
            self.assertEqual(workbench.returncode, 0, workbench.stderr)
            self.assertTrue(workbench.stdout.strip().endswith("local/workbench.html"))
            compared = subprocess.run(cli + ["compare", str(evidence), str(manifest)], capture_output=True, text=True)
            self.assertEqual(compared.returncode, 0, compared.stdout + compared.stderr)
            blocked = subprocess.run(cli + ["finish", str(evidence), str(required)], capture_output=True, text=True)
            self.assertEqual(blocked.returncode, 1, blocked.stdout + blocked.stderr)
            self.assertIn("closeout reflection", blocked.stdout)

    def test_cli_doctor_registers_trusted_adapters_and_json_is_machine_readable(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli = [sys.executable, str(RUNTIME / "scripts" / "xenia.py"), "--project", tmp, "--run-id", "r1", "--json"]
            result = subprocess.run(cli + ["doctor"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertIn("docx-create", report["actions"])
            self.assertIn("media-transform", report["actions"])
            self.assertIn("web-proof", report["actions"])
            self.assertIn("node", report["adapters"]["web"])
            bad = Path(tmp, "bad-adapters.json")
            bad.write_text(json.dumps({"shell": "/bin/sh"}), encoding="utf-8")
            failed = subprocess.run(cli[:-1] + ["--adapter-config", str(bad), "--json", "doctor"], capture_output=True, text=True)
            self.assertEqual(failed.returncode, 2)
            self.assertIn("unknown adapter configuration", json.loads(failed.stdout)["error"])

    def test_local_adapter_records_success_and_transport_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"made":true}', encoding="utf-8")
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            calls = []
            def transport(request, timeout):
                calls.append((request.full_url, json.loads(request.data.decode("utf-8")), timeout))
                artifact = {"path": "out.json", "content": {"made": "local"}, "base_hash": file_hash(root / "out.json")}
                response = {"artifacts": [artifact]}
                return Response(json.dumps({"model":"local-small","response":json.dumps(response),"done":True,"prompt_eval_count":3,"eval_count":2}).encode())
            receipt = run_local(runtime, "s1", packet(), model="local-small", adapter=OllamaAdapter(timeout=1, transport=transport), timeout_seconds=1)
            self.assertEqual(receipt["status"], "passed")
            self.assertEqual(receipt["model"], "local-small")
            self.assertEqual(receipt["request_model"], "local-small")
            self.assertEqual(receipt["routing"]["route"], "local")
            self.assertEqual(receipt["routing"]["reason"], "explicit configured local model")
            self.assertEqual(json.loads(root.joinpath("out.json").read_text()), {"made": "local"})
            self.assertEqual(calls[0][0], "http://127.0.0.1:11434/api/generate")
            self.assertEqual(calls[0][2], 1.0)
            stored_format = runtime.read()["receipts"]["s1"]["request"]["response_format"]
            self.assertEqual(calls[0][1]["format"], stored_format)
            self.assertEqual(stored_format["properties"]["artifacts"]["items"]["properties"]["path"]["enum"], ["out.json"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"made":true}', encoding="utf-8")
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def down(request, timeout): raise OSError("offline")
            with self.assertRaises(Exception):
                run_local(runtime, "s1", packet(), model="local-small", adapter=OllamaAdapter(transport=down))
            state = runtime.read()
            self.assertEqual(state["stages"][0]["status"], "failed")
            self.assertEqual(state["receipts"]["s1"]["status"], "failed")
            with self.assertRaisesRegex(IntegrationError, "pending"):
                # A manually injected pending receipt is never retried by this helper.
                state["receipts"]["s1"]["status"] = "running"; state["stages"][0]["status"] = "running"
                from runtime.engine import write_atomic
                write_atomic(runtime.path, state)
                run_local(runtime, "s1", packet(), model="local-small", adapter=OllamaAdapter(transport=down))
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def complete(request, timeout):
                return Response(b'{"model":"local-small","response":"not json","done":true,"prompt_eval_count":1,"eval_count":1}')
            with self.assertRaisesRegex(IntegrationError, "local response must be JSON"):
                run_local(runtime, "s1", packet(), model="local-small", adapter=OllamaAdapter(transport=complete))
            failed = runtime.read()["receipts"]["s1"]
            self.assertEqual(failed["status"], "failed")
            self.assertIn("local response", failed["error"])
            self.assertEqual(failed["model"], "local-small")
            self.assertEqual(failed["usage"]["input_tokens"], 1)

    def test_local_timeout_is_bounded_and_budget_failure_is_persisted(self):
        with self.assertRaises(AdapterError): OllamaAdapter(timeout=0)
        with self.assertRaises(AdapterError): OllamaAdapter(timeout=61)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text("{}")
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local", budget={"max_active_seconds": 1, "max_attempts": 2})])
            with self.assertRaisesRegex(IntegrationError, "stage budget"):
                run_local(runtime, "s1", packet(), model="local-small", timeout_seconds=2)
            state = runtime.read()
            self.assertEqual(state["receipts"]["s1"]["status"], "failed")
            self.assertIn("stage budget", state["receipts"]["s1"]["error"])
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            with self.assertRaisesRegex(IntegrationError, "finite number"):
                run_local(runtime, "s1", packet(), model="local-small", timeout_seconds=float("nan"))
            self.assertFalse(runtime.read()["receipts"])

    def test_content_artifact_mode_wraps_only_valid_bare_json_with_controller_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"old":true}')
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            payloads = []
            def transport(request, timeout):
                payloads.append(json.loads(request.data.decode()))
                return Response(b'{"model":"local-small","response":"{\\"summary\\":\\"made\\"}","done":true,"prompt_eval_count":2,"eval_count":3}')
            receipt = run_local(runtime, "s1", content_packet(), model="local-small", artifact_mode="content",
                                adapter=OllamaAdapter(timeout=1, transport=transport), timeout_seconds=1)
            self.assertEqual(receipt["status"], "passed")
            self.assertEqual(json.loads(root.joinpath("out.json").read_text()), {"summary": "made"})
            self.assertEqual(receipt["artifact_mode"], "content")
            self.assertEqual(receipt["content_schema"]["type"], "object")
            self.assertNotIn("path", json.dumps(payloads[0]["format"]))
            self.assertNotIn("artifacts", json.dumps(payloads[0]["format"]))

    def test_content_artifact_mode_rejects_malformed_schema_multioutput_and_stale_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"old":true}')
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def malformed(request, timeout): return Response(b'{"model":"local-small","response":"not-json","done":true,"prompt_eval_count":1,"eval_count":1}')
            with self.assertRaisesRegex(IntegrationError, "content-mode"):
                run_local(runtime, "s1", content_packet(), model="local-small", artifact_mode="content", adapter=OllamaAdapter(timeout=1, transport=malformed), timeout_seconds=1)
            self.assertEqual(root.joinpath("out.json").read_text(), '{"old":true}')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"old":true}')
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def invalid(request, timeout): return Response(b'{"model":"local-small","response":"{\\"summary\\":\\"\\"}","done":true,"prompt_eval_count":1,"eval_count":1}')
            with self.assertRaisesRegex(IntegrationError, "content string"):
                run_local(runtime, "s1", content_packet(), model="local-small", artifact_mode="content", adapter=OllamaAdapter(timeout=1, transport=invalid), timeout_seconds=1)
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local", outputs=["one.json", "two.json"])])
            with self.assertRaisesRegex(IntegrationError, "exactly one"):
                run_local(runtime, "s1", content_packet(), model="local-small", artifact_mode="content")
            self.assertFalse(runtime.read()["receipts"])
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            bad_schema = content_packet(); bad_schema["output_contract"] = {"$ref": "https://example.invalid/schema"}; bad_schema["packet_hash"] = packet_hash(bad_schema)
            with self.assertRaisesRegex(IntegrationError, "schema type"):
                run_local(runtime, "s1", bad_schema, model="local-small", artifact_mode="content")
            self.assertFalse(runtime.read()["receipts"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"old":true}')
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def stale(request, timeout):
                root.joinpath("out.json").write_text('{"changed":true}')
                return Response(b'{"model":"local-small","response":"{\\"summary\\":\\"made\\"}","done":true,"prompt_eval_count":1,"eval_count":1}')
            with self.assertRaisesRegex(IntegrationError, "changed after request"):
                run_local(runtime, "s1", content_packet(), model="local-small", artifact_mode="content", adapter=OllamaAdapter(timeout=1, transport=stale), timeout_seconds=1)
            self.assertEqual(root.joinpath("out.json").read_text(), '{"changed":true}')

    def test_local_artifact_base_hash_and_finish_telemetry_are_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text('{"old":true}', encoding="utf-8")
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="local")])
            def wrong_base(request, timeout):
                response = {"artifacts": [{"path": "out.json", "content": {"new": True}, "base_hash": "0" * 64}]}
                return Response(json.dumps({"model":"local-small","response":json.dumps(response),"done":True}).encode())
            with self.assertRaisesRegex(IntegrationError, "base_hash"):
                run_local(runtime, "s1", packet(), model="local-small", adapter=OllamaAdapter(transport=wrong_base))
            self.assertEqual(root.joinpath("out.json").read_text(encoding="utf-8"), '{"old":true}')
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); _, candidate = self.evidence_pair(tmp)
            result = finish(runtime, [candidate], required={"selected_media": ["web"]})
            self.assertEqual(result["artifact_status"], "passed")
            self.assertEqual(result["feedback_transport_status"], "required")
            telemetry = result["closeout_request"]["telemetry"]
            self.assertEqual(telemetry["execution"]["deterministic_actions"], 1)
            self.assertEqual(telemetry["execution"]["model_calls"], 0)
            self.assertEqual(telemetry["elapsed_availability"], "complete")

    def test_finish_preserves_artifact_proof_when_feedback_transport_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); _, candidate = self.evidence_pair(tmp)
            reflection = Path(tmp, "reflection.json")
            reflection.write_text(json.dumps({"version": 1, "session_key": "r1", "summary": "done", "outcome": "done",
                                              "corrections": [], "operations": {}, "model_usage": {}, "next_experiment": "none"}), encoding="utf-8")
            class Failed:
                returncode = 2; stderr = "offline"; stdout = ""
            result = finish(runtime, [candidate], required={"selected_media": ["web"]}, reflection_file="reflection.json",
                            session_key="r1", runner=lambda *args, **kwargs: Failed())
            self.assertEqual(result["artifact_status"], "passed")
            self.assertEqual(result["feedback_transport_status"], "failed")
            self.assertEqual(result["status"], "blocked")

    def test_failed_stage_still_requests_reflection_without_changing_artifact_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage()])
            result = finish(runtime, [], required={"selected_media": ["web"]}, host_session_id="host-only-opaque-id")
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["artifact_status"], "blocked")
            self.assertEqual(result["feedback_transport_status"], "required")
            self.assertEqual(result["closeout_request"]["dedupe_scope"], "hashed_host_session_id")
            self.assertNotIn("host-only-opaque-id", json.dumps(result))

    def test_telemetry_keeps_failed_retry_and_partial_usage_without_cached_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("out.json").write_text("{}")
            runtime = Runtime(tmp, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage(execution_class="host")])
            request = runtime.request("s1", packet(), model="gpt-5.6-luna")
            runtime.fail_request("s1", "offline", availability="unavailable")
            request = runtime.request("s1", packet(), model="gpt-5.6-luna")
            receipt = runtime.accept("s1", {"completed": True, "packet_hash": request["packet_hash"], "text": "ok",
                                             "telemetry": {"actual_model": "actual", "actual_effort": "low", "input_tokens": 3, "output_tokens": 2, "total_tokens": 5}, "attempts": 1})
            self.assertEqual(receipt["attempts"], 2)
            state = runtime.read(); self.assertEqual(len(state["attempt_history"]), 2)
            self.assertTrue(any(item["status"] == "failed" and item["error"] == "offline" for item in state["attempt_history"].values()))
            telemetry = _closeout_telemetry(state)
            self.assertEqual(telemetry["execution"], {"finalized_attempts": 2, "deterministic_actions": 0, "deterministic_retries": 0, "model_calls": 2, "model_retries": 1})
            self.assertEqual(telemetry["counts"]["input_tokens"], 3)
            self.assertEqual(telemetry["count_completeness"]["input_tokens"], "partial")
            self.assertIn("actual", telemetry["actual_models"])
            self.assertIn("unavailable", telemetry["usage_availability"])
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp)
            runtime.execute("s1", "write-json", {"output": "out.json", "value": {"ok": True}})
            runtime.resume()
            telemetry = _closeout_telemetry(runtime.read())
            self.assertEqual(telemetry["execution"]["finalized_attempts"], 1)
            self.assertEqual(telemetry["execution"]["deterministic_actions"], 1)

    def test_finish_merges_authoritative_telemetry_into_temporary_reflection_with_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = self.deterministic_run(tmp); _, candidate = self.evidence_pair(tmp)
            reflection = Path(tmp, "reflection.json")
            reflection.write_text(json.dumps({"version": 1, "session_key": "closeout-1", "summary": "done", "outcome": "done",
                                              "corrections": [], "operations": {"user": 1}, "model_usage": {"user": 1}, "next_experiment": "none"}))
            captured = {}
            class Completed:
                returncode = 0; stderr = ""; stdout = "pending:local"
            def runner(argv, **kwargs):
                captured["argv"] = argv; captured["kwargs"] = kwargs
                captured["reflection"] = json.loads(Path(argv[3]).read_text())
                return Completed()
            result = finish(runtime, [candidate], required={"selected_media": ["web"]}, reflection_file="reflection.json", session_key="closeout-1", runner=runner)
            self.assertEqual(result["feedback_transport_status"], "finalized")
            self.assertEqual(captured["kwargs"]["timeout"], 30)
            self.assertEqual(captured["reflection"]["operations"]["runtime_deterministic_actions"], 1)
            self.assertNotIn("receipts", json.dumps(captured["reflection"]))
            self.assertFalse(Path(captured["argv"][3]).exists())


if __name__ == "__main__": unittest.main()
