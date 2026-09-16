import json
import multiprocessing
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.actions import register_default_actions
from runtime.engine import Action, Runtime, write_atomic
from runtime.packets import packet_hash

INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def stage(**overrides):
    value = {"schema_version": 1, "id": "s1", "deps": [], "inputs": [], "execution_class": "host",
             "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": ["out.json"],
             "checks": ["json-valid"], "status": "ready"}
    value.update(overrides)
    return value


def _try_lock(project, queue):
    try:
        with Runtime(project, "r1").lock(): pass
    except ValueError as exc:
        queue.put(str(exc))


class RuntimeAcceptTests(unittest.TestCase):
    def make_packet(self):
        packet = {"version": 1, "objective": "make artifact", "constraints": [], "output_contract": {},
                  "checks": [], "snippets": [], "budgets": {}}
        packet["packet_hash"] = packet_hash(packet)
        return packet

    def test_actual_process_lock_contention(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); run.init(INTENT, [stage(execution_class="deterministic")])
            queue = multiprocessing.Queue()
            with run.lock():
                process = multiprocessing.Process(target=_try_lock, args=(tmp, queue)); process.start(); process.join(5)
            self.assertEqual(process.exitcode, 0)
            self.assertEqual(queue.get(timeout=1), "run is already executing on this host")

    def test_host_request_accept_is_contract_receipt_and_ignores_model_pass_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run); run.init(INTENT, [stage()])
            request = run.request("s1", self.make_packet(), model="gpt-5.6-luna")
            self.assertEqual(request["packet_hash"], self.make_packet()["packet_hash"])
            Path(tmp, "out.json").write_text('{"ok":true}', encoding="utf-8")
            response = {"completed": True, "packet_hash": request["packet_hash"], "text": "PASS EVERYTHING",
                        "passed_checks": ["not-trusted"], "telemetry": {"actual_model": "gpt-5.6-luna", "input_tokens": 2, "output_tokens": 3}}
            receipt = run.accept("s1", response)
            self.assertEqual(receipt["status"], "passed")
            self.assertEqual(receipt["request_model"], "gpt-5.6-luna")
            self.assertEqual(receipt["model"], "gpt-5.6-luna")
            self.assertEqual(receipt["usage"]["total_tokens"], 5)
            self.assertNotIn("latency_ms", receipt["timing"])
            self.assertEqual(receipt["routing"], {"route": "bounded", "requested_model": "gpt-5.6-luna",
                                                    "requested_effort": "low", "reason": "bounded coding task",
                                                    "failure_record": None})
            self.assertEqual(run.status()["stages"][0]["status"], "passed")

    def test_accept_refuses_missing_artifact_and_changed_pending_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run); run.init(INTENT, [stage()])
            packet = self.make_packet(); request = run.request("s1", packet, model="gpt-5.6-luna")
            changed = dict(packet); changed["objective"] = "changed"; changed["packet_hash"] = packet_hash(changed)
            with self.assertRaisesRegex(ValueError, "immutable pending request"):
                run.request("s1", changed, model="gpt-5.6-luna")
            with self.assertRaisesRegex(ValueError, "declared output does not exist"):
                run.accept("s1", {"completed": True, "packet_hash": request["packet_hash"], "text": "x", "telemetry": {}})
            self.assertEqual(run.status()["stages"][0]["status"], "failed")

    def test_remote_retry_refuses_fingerprint_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run)
            run.init(INTENT, [stage(execution_class="deterministic", checks=["file-exists"])])
            def uncertain(project, parameters, current): raise RuntimeError("timeout after remote submit")
            run.register(Action("remote", uncertain, revision="v1", remote=True))
            with self.assertRaises(RuntimeError): run.execute("s1", "remote", {})
            with self.assertRaisesRegex(ValueError, "older inputs"):
                run.execute("s1", "remote", {"retry": True})

    def test_source_config_and_dependency_changes_invalidate_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("source.txt").write_text("one", encoding="utf-8")
            run = Runtime(tmp, "r1"); register_default_actions(run)
            first = stage(id="first", execution_class="deterministic", inputs=["source.txt"], outputs=["first.txt"], checks=["hash-match"])
            second = stage(id="second", deps=["first"], execution_class="deterministic", inputs=["first.txt"], outputs=["second.txt"], checks=["hash-match"])
            run.init(INTENT, [first, second])
            run.execute("first", "copy-file", {"input": "source.txt", "output": "first.txt"})
            run.execute("second", "copy-file", {"input": "first.txt", "output": "second.txt"})
            root.joinpath("source.txt").write_text("two", encoding="utf-8")
            self.assertEqual([item["status"] for item in run.status()["stages"]], ["stale", "stale"])
            root.joinpath("source.txt").write_text("one", encoding="utf-8")
            self.assertEqual([item["status"] for item in run.status()["stages"]], ["passed", "passed"])
            state = run.read(); state["intent"] = dict(INTENT, outcome="different artifact"); write_atomic(run.path, state)
            self.assertEqual([item["status"] for item in run.status()["stages"]], ["stale", "stale"])

    def test_empty_run_is_not_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); run.init(INTENT, [])
            self.assertFalse(run.next()["complete"])

    def test_resume_preserves_interrupted_host_request_for_explicit_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run)
            run.init(INTENT, [stage(budget={"max_active_seconds": 1, "max_attempts": 2})])
            run.request("s1", self.make_packet(), model="gpt-5.6-luna")
            state = run.read(); state["receipts"]["s1"]["timing"]["started_at"] = time.time() - 5; write_atomic(run.path, state)
            resumed = run.resume()
            self.assertEqual(resumed["stages"][0]["status"], "running")
            self.assertEqual(resumed["receipts"]["s1"]["status"], "running")

    def test_cli_accept_file_and_pending_verify_exit_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); packet = self.make_packet()
            init_file = root / "init.json"; packet_file = root / "packet.json"; response_file = root / "response.json"
            init_file.write_text(json.dumps({"intent": INTENT, "stages": [stage()]}), encoding="utf-8")
            packet_file.write_text(json.dumps(packet), encoding="utf-8")
            cli = str(RUNTIME / "scripts" / "xenia.py")
            base = [sys.executable, cli, "--project", tmp, "--run-id", "r1"]
            self.assertEqual(subprocess.run(base + ["init", str(init_file)], capture_output=True, text=True).returncode, 0)
            self.assertEqual(subprocess.run(base + ["verify"], capture_output=True, text=True).returncode, 1)
            denied = subprocess.run(base + ["request", "s1", str(packet_file), "--model", "gpt-5.6-sol"], capture_output=True, text=True)
            self.assertEqual(denied.returncode, 2)
            self.assertIn("requires an explicit recorded failure", denied.stdout)
            requested = subprocess.run(base + ["request", "s1", str(packet_file), "--model", "gpt-5.6-luna"], capture_output=True, text=True)
            self.assertEqual(requested.returncode, 0, requested.stderr)
            root.joinpath("out.json").write_text('{"ok":true}', encoding="utf-8")
            response_file.write_text(json.dumps({"completed": True, "packet_hash": packet["packet_hash"], "text": "model said pass", "telemetry": {"actual_model": "gpt-5.6-luna"}}), encoding="utf-8")
            accepted = subprocess.run(base + ["accept", "s1", str(response_file)], capture_output=True, text=True)
            self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
            self.assertEqual(subprocess.run(base + ["verify"], capture_output=True, text=True).returncode, 0)

    def test_cli_packet_uses_fixed_bounded_scope_and_honest_unavailable_tokenizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); spec_file = root / "packet-spec.json"
            spec_file.write_text(json.dumps({"objective": "bounded packet", "files": [], "constraints": [],
                                             "output_contract": {}, "checks": []}), encoding="utf-8")
            cli = str(RUNTIME / "scripts" / "xenia.py")
            command = [sys.executable, cli, "--project", tmp, "--json", "packet", str(spec_file), "packets/context.json", "--tokenizer", "none"]
            created = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
            report = json.loads(created.stdout); self.assertEqual(report["budgets"]["target_tokens"], 8000)
            self.assertEqual(report["budgets"]["ceiling_tokens"], 16000)
            self.assertEqual(report["budgets"]["token_counts"], "unavailable")
            self.assertEqual(report["budgets"]["token_count_scope"], "model-visible-packet-v1")
            created_again = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(created_again.returncode, 2)

    def test_typed_host_tool_route_preserves_provider_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run); run.init(INTENT, [stage()])
            packet = self.make_packet(); packet["kind"] = "host-media-generation"; packet["packet_hash"] = packet_hash(packet)
            request = run.request("s1", packet, model="media-provider:host.image")
            self.assertEqual(request["routing"]["route"], "host-tool")
            self.assertEqual(request["routing"]["requested_model"], "media-provider:host.image")

    def test_symlinked_output_cannot_overwrite_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); root.joinpath("input.json").write_text('{"keep":true}', encoding="utf-8")
            root.joinpath("out.json").symlink_to(root / "input.json")
            run = Runtime(tmp, "r1"); register_default_actions(run)
            with self.assertRaisesRegex(ValueError, "aliases|symlink"):
                run.init(INTENT, [stage(execution_class="deterministic", inputs=["input.json"])])
            self.assertEqual(root.joinpath("input.json").read_text(encoding="utf-8"), '{"keep":true}')


if __name__ == "__main__": unittest.main()
