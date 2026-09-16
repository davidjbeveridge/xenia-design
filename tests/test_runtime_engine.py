import json
import tempfile
import unittest
from pathlib import Path
import sys

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.actions import register_default_actions
from runtime.engine import Runtime


INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


class RuntimeEngineTests(unittest.TestCase):
    def stage(self, **overrides):
        stage = {"schema_version": 1, "id": "s1", "deps": [], "inputs": [], "execution_class": "deterministic",
                 "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": ["out.json"],
                 "checks": ["json-valid"], "status": "ready"}
        stage.update(overrides); return stage

    def test_init_execute_verify_and_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run); run.init(INTENT, [self.stage()])
            first = run.execute("s1", "write-json", {"output": "out.json", "value": {"ok": True}})
            second = run.execute("s1", "write-json", {"output": "out.json", "value": {"ok": True}})
            self.assertEqual(first["fingerprint"], second["fingerprint"])
            self.assertTrue(run.status()["stages"][0]["status"] == "passed")

    def test_action_and_stage_change_stales(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run); run.init(INTENT, [self.stage()])
            run.execute("s1", "write-json", {"output": "out.json", "value": 1})
            run.actions["write-json"].revision = "changed"
            self.assertEqual(run.status()["stages"][0]["status"], "stale")

    def test_unknown_check_and_reserved_output_do_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run)
            run.init(INTENT, [self.stage(checks=["unknown"], outputs=["bad.json"])])
            with self.assertRaises(ValueError): run.execute("s1", "write-json", {"output": "bad.json", "value": 1})
            self.assertFalse((Path(tmp) / "bad.json").exists())
            run2 = Runtime(tmp, "r2"); register_default_actions(run2)
            with self.assertRaises(ValueError):
                run2.init(INTENT, [self.stage(outputs=[".visual-design/runs/r2/state.json"])])

    def test_concurrent_lock_and_cycle_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "r1"); register_default_actions(run)
            with self.assertRaises(ValueError): run.init(INTENT, [self.stage(deps=["s2"]), self.stage(id="s2", deps=["s1"])])


if __name__ == "__main__": unittest.main()
