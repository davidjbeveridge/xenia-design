import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.evaluation_requests import EvaluationRequestError, prepare_evaluation_request, validate_evaluation_response
from runtime.packets import AdapterError, HostAdapter, packet_hash


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class EvaluationRequestTests(unittest.TestCase):
    def write_json(self, root, name, value):
        path = root / name; path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
        return {"path": name, "sha256": digest(path)}

    def setup(self, root):
        anchor = self.write_json(root, "anchor.json", {"status": "approved"})
        fixture = self.write_json(root, "task.json", {"kind": "executable-task-fixture", "task_id": "task-a"})
        qualification = self.write_json(root, "qualification.json", {"status": "qualified", "route": "baseline_frontier", "model": "gpt-6-astra", "effort": "high"})
        manifest = {"schema_version": 1, "evaluation_id": "benchmark-fixture", "seeds": [7],
                    "task_budget": {"max_active_seconds": 1200, "max_repair_cycles": 2},
                    "tasks": [{"id": "task-a", "smoke": True}],
                    "routes": {"baseline_frontier": {"tasks": "all", "seeds": "all", "max_runs": 1},
                               "new_frontier_ablation": {"tasks": "all", "seeds": "all", "max_runs": 1}},
                    "prerequisites": {"quality_anchors": [anchor], "task_fixtures": {"task-a": fixture},
                                      "route_qualifications": {"baseline_frontier": {"model": "gpt-6-astra", "effort": "high", "evidence": qualification}}}}
        manifest_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        authorization = {"schema_version": 1, "kind": "routing-evaluation-authorization", "evaluation_id": "benchmark-fixture",
                         "manifest_hash": manifest_hash, "task_id": "task-a", "seed": 7, "route": "baseline_frontier",
                         "fixture_hash": fixture["sha256"], "approved": True, "rationale": "Fixed benchmark baseline comparison."}
        packet = {"version": 1, "objective": "fixture", "constraints": [], "output_contract": {}, "checks": [], "snippets": [], "budgets": {}}
        packet["packet_hash"] = packet_hash(packet)
        return manifest, authorization, packet

    def test_prepares_exact_authorized_frontier_request_and_response_is_uninspected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); manifest, authorization, packet = self.setup(root)
            request = prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)
            self.assertEqual(request["dispatch"], "host_required")
            self.assertEqual(request["route"]["model"], "gpt-6-astra")
            self.assertEqual(request["boundaries"], {"max_active_seconds": 1200, "max_repair_cycles": 2})
            response = {"completed": True, "request_hash": request["request_hash"], "actual_model": "gpt-6-astra", "actual_effort": "high",
                        "telemetry": {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5}, "latency_ms": None,
                        "active_seconds": 1200, "repair_cycles": 2,
                        "output_evidence": [{"path": "outputs/proof.json", "sha256": "b" * 64}]}
            result = validate_evaluation_response(request, response)
            self.assertEqual(result["status"], "completed_uninspected")
            self.assertEqual(result["quality_status"], "uninspected")
            response["active_seconds"] = 1.25
            self.assertEqual(validate_evaluation_response(request, response)["active_seconds"], 1.25)
            for field, value in (("active_seconds", 1200.1), ("active_seconds", True), ("repair_cycles", 3), ("repair_cycles", 1.5)):
                bad = dict(response, **{field: value})
                with self.subTest(field=field, value=value), self.assertRaisesRegex(EvaluationRequestError, "boundaries"):
                    validate_evaluation_response(request, bad)
            request["packet"]["objective"] = "tampered"
            with self.assertRaisesRegex(EvaluationRequestError, "hash is stale"):
                validate_evaluation_response(request, response)

    def test_missing_approval_stale_fixture_and_unqualified_route_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); manifest, authorization, packet = self.setup(root)
            denied = dict(authorization, approved=False)
            with self.assertRaisesRegex(EvaluationRequestError, "approved"):
                prepare_evaluation_request(root, manifest, denied, "task-a", 7, "baseline_frontier", packet)
            root.joinpath("task.json").write_text(json.dumps({"kind": "executable-task-fixture", "task_id": "task-a", "changed": True}), encoding="utf-8")
            with self.assertRaisesRegex(EvaluationRequestError, "stale"):
                prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)

    def test_bool_versions_seeds_and_non_json_nested_values_fail_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); manifest, authorization, packet = self.setup(root)
            manifest["schema_version"] = True
            with self.assertRaisesRegex(EvaluationRequestError, "schema_version"):
                prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)
            manifest["schema_version"] = 1; manifest["seeds"] = [True]
            with self.assertRaisesRegex(EvaluationRequestError, "seeds"):
                prepare_evaluation_request(root, manifest, authorization, "task-a", True, "baseline_frontier", packet)
            manifest, authorization, packet = self.setup(root); packet["nested"] = {"not-json"}
            with self.assertRaisesRegex(EvaluationRequestError, "evaluation packet"):
                prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); manifest, authorization, packet = self.setup(root)
            manifest["prerequisites"]["route_qualifications"]["baseline_frontier"]["evidence"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(EvaluationRequestError, "stale"):
                prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)

    def test_normal_host_adapter_remains_frontier_fail_closed_and_response_mismatch_blocks(self):
        packet = {"version": 1, "objective": "x", "constraints": [], "output_contract": {}, "checks": [], "snippets": [], "budgets": {}}
        packet["packet_hash"] = packet_hash(packet)
        with self.assertRaises(AdapterError): HostAdapter().emit_request(packet, model="gpt-6-astra")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); manifest, authorization, packet = self.setup(root)
            request = prepare_evaluation_request(root, manifest, authorization, "task-a", 7, "baseline_frontier", packet)
            response = {"completed": True, "request_hash": request["request_hash"], "actual_model": "wrong", "actual_effort": "high",
                        "telemetry": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}, "latency_ms": 1,
                        "active_seconds": 1201, "repair_cycles": 0, "output_evidence": [{"path": "out.json", "sha256": "c" * 64}]}
            with self.assertRaisesRegex(EvaluationRequestError, "actual model"):
                validate_evaluation_response(request, response)


if __name__ == "__main__":
    unittest.main()
