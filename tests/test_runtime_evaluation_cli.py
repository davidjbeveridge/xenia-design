import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "scripts" / "evaluate_runtime.py"
PYTHON = Path(os.environ.get("XENIA_TEST_PYTHON", sys.executable))
MANIFEST = {
    "seeds": [1], "task_budget": {"max_active_seconds": 1200, "max_repair_cycles": 2},
    "tasks": [{"id": "a", "smoke": True}],
    "routes": {
        "baseline_frontier": {"tasks": "all", "seeds": "all", "max_runs": 1},
        "new_terra_luna": {"tasks": "all", "seeds": "all", "max_runs": 1},
    },
    "acceptance": {"mechanical_model_roundtrip_reduction_min": .5, "success_rate_drop_max": .05},
    "missing_before_runs": ["approved quality anchors", "frozen executable task fixtures", "qualified routes", "rendered and listening evidence adapters"],
}


def run(*args, cwd):
    return subprocess.run([str(PYTHON), str(SCRIPT), *map(str, args)], cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)


def record(matrix_row, **changes):
    item = {
        **matrix_row, "status": "success", "actual_model_digest": "digest", "actual_model_available": True,
        "usage": {"input_tokens": 10}, "latency_seconds": 1, "roundtrip_count": 2,
        "mechanical_flag": True, "mechanical_call_count": 2, "active_seconds": 1200,
        "repair_cycles": 2, "evidence_hashes": [hashlib.sha256(matrix_row["run_id"].encode()).hexdigest()],
        "protected_regressions": [], "preference": "tie",
    }
    item.update(changes)
    return item


class EvaluationCliTests(unittest.TestCase):
    def write(self, directory, name, value):
        path = Path(directory) / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def records(self):
        return [record({"run_id": "baseline_frontier:a:1", "route": "baseline_frontier", "task_id": "a", "seed": 1}), record({"run_id": "new_terra_luna:a:1", "route": "new_terra_luna", "task_id": "a", "seed": 1}, mechanical_call_count=1)]

    def test_matrix_remains_definition_only_until_explicit_prerequisites_exist(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = self.write(temporary, "manifest.json", MANIFEST)
            result = run("matrix", "--manifest", manifest, cwd=temporary)
            self.assertEqual(result.returncode, 0)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "definition_only")
            self.assertEqual(len(payload["matrix"]), 2)
            self.assertEqual(payload["model_calls"], 0)
            ready = dict(MANIFEST, missing_before_runs=[], approved_quality_anchors=True, frozen_executable_task_fixtures=True, route_qualifications={"baseline_frontier": "qualified", "new_terra_luna": "qualified"})
            manifest = self.write(temporary, "ready.json", ready)
            self.assertEqual(json.loads(run("matrix", "--manifest", manifest, cwd=temporary).stdout)["status"], "ready")

    def test_validate_and_summarize_keep_missing_and_failed_attempts_honest(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = self.write(temporary, "manifest.json", MANIFEST)
            malformed = self.write(temporary, "malformed.json", [{"run_id": "bad"}])
            self.assertEqual(run("validate-records", "--manifest", manifest, "--records", malformed, cwd=temporary).returncode, 2)
            records = self.records(); records[1]["status"] = "failed"
            records_path = self.write(temporary, "records.json", records)
            validated = json.loads(run("validate-records", "--manifest", manifest, "--records", records_path, cwd=temporary).stdout)
            self.assertEqual(validated["status"], "available")
            self.assertEqual(validated["primary"]["failures"], 1)
            summary = json.loads(run("summarize", "--manifest", manifest, "--records", records_path, cwd=temporary).stdout)
            self.assertEqual(summary["primary"]["failures"], 1)
            self.assertFalse(summary["qualified"])

    def test_blind_separates_public_metadata_and_private_mapping_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = self.write(temporary, "manifest.json", MANIFEST)
            rows = self.records(); rows[0]["actual_model"] = "frontier-internal"
            records = self.write(temporary, "records.json", rows)
            public, private = Path(temporary) / "public.json", Path(temporary) / "private.json"
            result = run("blind", "--manifest", manifest, "--records", records, "--seed", "9", "--public-output", public, "--private-output", private, cwd=temporary)
            self.assertEqual(result.returncode, 0, result.stderr)
            public_text, private_text = public.read_text(encoding="utf-8"), private.read_text(encoding="utf-8")
            self.assertNotIn("baseline_frontier", public_text)
            self.assertNotIn("new_terra_luna", public_text)
            self.assertNotIn("digest", public_text)
            self.assertNotIn("frontier-internal", public_text)
            self.assertIn("baseline_frontier", private_text)
            self.assertEqual(private.stat().st_mode & 0o777, 0o600)
            self.assertEqual(run("blind", "--manifest", manifest, "--records", records, "--seed", "9", "--public-output", public, "--private-output", Path(temporary) / "other-private.json", cwd=temporary).returncode, 2)
            self.assertEqual(public.read_text(encoding="utf-8"), public_text)


if __name__ == "__main__":
    unittest.main()
