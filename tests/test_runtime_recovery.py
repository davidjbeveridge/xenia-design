import json
import os
import tempfile
import unittest
from pathlib import Path
import sys

RUNTIME = Path(__file__).parents[1] / "skills" / "xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.actions import register_default_actions
from runtime.engine import Action, Runtime, write_atomic
from runtime.packets import packet_hash

INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def stage(**overrides):
    value = {"schema_version": 1, "id": "s1", "deps": [], "inputs": [], "execution_class": "deterministic",
             "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": ["out.json"],
             "checks": ["json-valid"], "status": "ready"}
    value.update(overrides); return value


class RuntimeRecoveryTests(unittest.TestCase):
    def _running_deterministic(self, root, process):
        run = Runtime(root, "r1"); register_default_actions(run); run.init(INTENT, [stage()])
        state = run.read(); item = state["stages"][0]; item["status"] = "running"
        receipt = run._receipt(stage_id="s1", packet_id="action:test", status="running", outputs=["out.json"],
                               tool="write-json", model=None, input_hash="0" * 64, output_hash="0" * 64,
                               started=0, action="write-json", fingerprint="test", parameters={}, remote=False, attempts=1)
        state["receipts"]["s1"] = receipt; state["processes"]["s1"] = process; write_atomic(run.path, state)
        return run

    def test_resume_leaves_live_process_untouched_and_marks_pid_reuse_dead(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed = Runtime(tmp, "live"); register_default_actions(seed); live = seed._process_record("synchronous-action")
            run = self._running_deterministic(tmp, live)
            resumed = run.resume()
            self.assertEqual(resumed["stages"][0]["status"], "running")
            self.assertEqual(resumed["processes"]["s1"], live)
        with tempfile.TemporaryDirectory() as tmp:
            seed = Runtime(tmp, "dead"); register_default_actions(seed); reused = seed._process_record("synchronous-action")
            reused["start_token"] = "0" * 64
            run = self._running_deterministic(tmp, reused)
            resumed = run.resume()
            self.assertEqual(resumed["stages"][0]["status"], "failed")
            self.assertNotIn("s1", resumed["processes"])

    def test_pending_model_request_survives_dead_local_caller(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run)
            run.init(INTENT, [stage(execution_class="local")])
            packet = {"version": 1, "objective": "bounded", "constraints": [], "output_contract": {}, "checks": [], "snippets": [], "budgets": {}}
            packet["packet_hash"] = packet_hash(packet)
            run.request("s1", packet, model="local-small")
            record = run.begin_local_process("s1"); self.assertEqual(set(record) >= {"pid", "host", "start_token", "started_at", "kind"}, True)
            state = run.read(); state["processes"]["s1"]["start_token"] = "0" * 64; write_atomic(run.path, state)
            resumed = run.resume()
            self.assertEqual(resumed["stages"][0]["status"], "running")
            self.assertEqual(resumed["receipts"]["s1"]["status"], "running")
            self.assertNotIn("s1", resumed["processes"])

    def test_closure_and_normalized_configuration_invalidate_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); closure = root / "renderer.mjs"; closure.write_text("v1", encoding="utf-8")
            def render(project, parameters, current):
                Path(project, "out.json").write_text("{}", encoding="utf-8")
                return {"trusted_action": "render"}
            run = Runtime(root, "r1"); register_default_actions(run)
            run.register(Action("render", render, revision="v1", closure=(closure,), provenance={"renderer": "fixed", "config": {"mode": "one"}}))
            run.init(INTENT, [stage()]); run.execute("s1", "render", {})
            self.assertEqual(run.status()["stages"][0]["status"], "passed")
            closure.write_text("v2", encoding="utf-8")
            self.assertEqual(run.status()["stages"][0]["status"], "stale")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); closure = root / "renderer.mjs"; closure.write_text("v1", encoding="utf-8")
            def render(project, parameters, current):
                Path(project, "out.json").write_text("{}", encoding="utf-8")
                return {"trusted_action": "render"}
            first = Runtime(root, "r1"); register_default_actions(first)
            first.register(Action("render", render, revision="v1", closure=(closure,), provenance={"config": {"mode": "one"}}))
            first.init(INTENT, [stage()]); first.execute("s1", "render", {})
            second = Runtime(root, "r1"); register_default_actions(second)
            second.register(Action("render", render, revision="v1", closure=(closure,), provenance={"config": {"mode": "two"}}))
            self.assertEqual(second.status()["stages"][0]["status"], "stale")


if __name__ == "__main__": unittest.main()
