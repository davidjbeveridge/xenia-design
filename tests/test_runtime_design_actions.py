import copy
import json
import tempfile
import unittest
from pathlib import Path
import sys

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.design_actions import project_data, register_design_actions, search_treatments
from runtime.actions import register_runtime_actions
from runtime.engine import Runtime


INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard", "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"], "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [], "representation_constraints": {}}


def spec():
    return {"canonical": {"entities": [{"id": "a", "type": "part", "label": "A"}, {"id": "b", "type": "part", "label": "B"}], "edges": [{"id": "join", "source": "a", "target": "b", "type": "joins"}], "claims": [{"id": "c", "text": "A joins B", "status": "verified", "source": "record", "data": {"confidence": "high"}}]}, "topology": {"name": "line", "positions": {"a": {"x": 0, "y": 0}, "b": {"x": 100, "y": 0}}, "groups": {"all": ["a", "b"]}}, "theme": {"name": "light", "colors": {"background": "white"}, "type": {"body": "sans"}}, "scenario": {"name": "full", "entity_ids": ["a", "b"], "edge_ids": ["join"], "claim_ids": ["c"], "values": {"c": {"source": "record", "data": {"confidence": "high"}}}}}


class DesignActionTests(unittest.TestCase):
    def test_standard_registry_exposes_design_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Runtime(tmp, "registry")
            register_runtime_actions(run)
            self.assertIn("project-data", run.actions)
            self.assertIn("search-treatments", run.actions)

    def stage(self, inputs=None):
        return {"schema_version": 1, "id": "s1", "deps": [], "inputs": inputs or ["spec.json"], "execution_class": "deterministic", "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": ["result.json"], "checks": ["json-valid"], "status": "ready"}

    def test_project_data_runtime_reuse_and_input_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "spec.json").write_text(json.dumps(spec()))
            run = Runtime(root, "r1"); register_design_actions(run); run.register_check("json-valid", lambda p, s: json.loads(p.read_text()))
            run.init(INTENT, [self.stage()])
            first = run.execute("s1", "project-data", {"spec": "spec.json", "output": "result.json"})
            second = run.execute("s1", "project-data", {"spec": "spec.json", "output": "result.json"})
            self.assertEqual(first["fingerprint"], second["fingerprint"])
            changed = spec(); changed["theme"]["colors"]["background"] = "black"; (root / "spec.json").write_text(json.dumps(changed))
            self.assertEqual(run.status()["stages"][0]["status"], "stale")
            run.execute("s1", "project-data", {"spec": "spec.json", "output": "result.json"})
            self.assertEqual(run.status()["stages"][0]["status"], "passed")

    def test_search_treatments_is_bounded_and_uninspected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); payload = {"axes": {"topology": ["line", "grid"], "temporal_structure": ["before", "after"], "focal_hierarchy": ["one"], "interaction": ["none"], "representation": ["nodes"]}, "seed": 3, "media": "web", "count": 4}
            (root / "spec.json").write_text(json.dumps(payload)); stage = self.stage()
            result = search_treatments(root, {"spec": "spec.json", "output": "result.json"}, {**stage, "action": "search-treatments"})
            self.assertEqual(result["inspection"], "uninspected")
            self.assertTrue((root / "result.json").is_file())

    def test_malformed_params_sources_and_protected_output_fail_without_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "spec.json").write_text(json.dumps(spec()))
            stage = {**self.stage(), "action": "project-data"}
            with self.assertRaises(ValueError): project_data(root, {"spec": "missing.json", "output": "result.json"}, stage)
            with self.assertRaises(ValueError): project_data(root, {"spec": "spec.json", "output": "spec.json"}, stage)
            bad = copy.deepcopy(spec()); bad["scenario"]["values"]["c"]["data"]["confidence"] = "invented"; (root / "spec.json").write_text(json.dumps(bad))
            with self.assertRaises(ValueError): project_data(root, {"spec": "spec.json", "output": "result.json"}, stage)
            self.assertFalse((root / "result.json").exists())


if __name__ == "__main__": unittest.main()
