import hashlib
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))
from runtime.evaluation import (  # noqa: E402
    EvaluationError, blind_pair_key, blind_pairs, expand_matrix, summarize_results,
    task_clustered_bootstrap, validate_run,
)


MAN = {
    "seeds": [1, 2, 3],
    "task_budget": {"max_active_seconds": 1200, "max_repair_cycles": 2},
    "tasks": [{"id": "a", "smoke": True}, {"id": "b", "smoke": False}],
    "routes": {
        "baseline_frontier": {"tasks": "all", "seeds": "all", "max_runs": 6},
        "new_terra_luna": {"tasks": "all", "seeds": "all", "max_runs": 6},
        "local_full": {"tasks": "all", "seeds": "all", "max_runs": 6, "requires": "qualification"},
    },
    "acceptance": {"mechanical_model_roundtrip_reduction_min": .5, "success_rate_drop_max": .05},
}


def evidence(run_id):
    return [hashlib.sha256(run_id.encode()).hexdigest()]


def row(matrix_row, **changes):
    result = dict(
        matrix_row, status="success", actual_model_digest="d", actual_model_available=True,
        usage={"input_tokens": 10, "output_tokens": None}, latency_seconds=1,
        roundtrip_count=2, mechanical_flag=True, mechanical_call_count=2,
        active_seconds=1200, repair_cycles=2, evidence_hashes=evidence(matrix_row["run_id"]),
        protected_regressions=[],
    )
    result.update(changes)
    return result


class EvaluationTests(unittest.TestCase):
    def primary_records(self):
        return [row(item, mechanical_call_count=4, mechanical_flag=True) for item in expand_matrix(MAN) if item["route"] != "local_full"]

    def test_missing_primary_is_inconclusive_but_optional_local_is_not_blocking(self):
        records = self.primary_records()
        complete = summarize_results(records, MAN)
        self.assertEqual(complete["status"], "available")
        self.assertEqual(complete["routes"]["local_full"]["missing"], 6)
        self.assertFalse(complete["qualified"])
        self.assertIn("preference", complete["quality"]["reason"])
        self.assertEqual(summarize_results(records[:-1], MAN)["status"], "inconclusive")

    def test_failures_and_timeouts_are_in_primary_denominator_and_reduction(self):
        records = self.primary_records()
        for item in records:
            if item["route"] == "new_terra_luna":
                item["mechanical_call_count"] = 2
        candidate = [item for item in records if item["route"] == "new_terra_luna"]
        candidate[0]["status"] = "failed"
        candidate[1]["status"] = "timeout"
        out = summarize_results(records, MAN)
        self.assertEqual(out["primary"]["failures"], 1)
        self.assertEqual(out["primary"]["timeouts"], 1)
        self.assertEqual(out["primary"]["mechanical_roundtrip_reduction"], .5)
        self.assertAlmostEqual(out["primary"]["success_rate_drop"], 2 / 6)
        self.assertFalse(out["primary"]["efficiency_pass"])

    def test_success_drop_five_point_boundary_passes(self):
        man = dict(MAN, seeds=list(range(20)), routes={
            "baseline_frontier": {"tasks": "all", "seeds": "all", "max_runs": 40},
            "new_terra_luna": {"tasks": "all", "seeds": "all", "max_runs": 40},
        })
        records = [row(item, mechanical_call_count=4, mechanical_flag=True) for item in expand_matrix(man)]
        for item in records:
            if item["route"] == "new_terra_luna":
                item["mechanical_call_count"] = 2
        candidate = [item for item in records if item["route"] == "new_terra_luna"]
        candidate[0]["status"] = "failed"
        candidate[1]["status"] = "failed"
        out = summarize_results(records, man)
        self.assertAlmostEqual(out["primary"]["success_rate_drop"], .05)
        self.assertTrue(out["primary"]["efficiency_pass"])

    def test_nan_negative_and_budget_violations_are_invalid(self):
        item = expand_matrix(MAN)[0]
        for changes in ({"latency_seconds": math.nan}, {"mechanical_call_count": -1}, {"active_seconds": 1201}):
            with self.subTest(changes=changes), self.assertRaises(EvaluationError):
                validate_run(row(item, **changes), MAN)

    def test_blinded_artifacts_hide_routes_and_randomize_ab_key(self):
        inputs = [
            {"run_id": "x:a:1", "route": "route-alpha", "task_id": "a", "seed": 1, "actual_model_digest": "model-alpha", "actual_model": "frontier-model", "arbitrary": "route-alpha", "evidence_hashes": ["a" * 64]},
            {"run_id": "y:a:1", "route": "route-beta", "task_id": "a", "seed": 1, "actual_model_digest": "model-beta", "evidence_hashes": ["b" * 64]},
        ]
        artifacts = blind_pairs(inputs, 7)
        self.assertEqual(artifacts, blind_pairs(inputs, 7))
        self.assertNotIn("route-alpha", repr(artifacts))
        self.assertNotIn("route-beta", repr(artifacts))
        self.assertNotIn("model-alpha", repr(artifacts))
        self.assertNotIn("frontier-model", repr(artifacts))
        self.assertNotIn("arbitrary", repr(artifacts))
        self.assertEqual(set(blind_pair_key(inputs, 7)["blind-001"].values()), {"route-alpha", "route-beta"})

    def test_bootstrap_means_repeated_seeds_per_task_and_is_order_invariant(self):
        records = [
            {"task_id": "a", "seed": 1, "route": "x", "preference_score": 1},
            {"task_id": "a", "seed": 1, "route": "y", "preference_score": 0},
            {"task_id": "a", "seed": 2, "route": "x", "preference_score": 0},
            {"task_id": "a", "seed": 2, "route": "y", "preference_score": 1},
            {"task_id": "b", "seed": 1, "route": "x", "preference_score": 1},
            {"task_id": "b", "seed": 1, "route": "y", "preference_score": .5},
        ]
        result = task_clustered_bootstrap(records, "x", "y", seed=4, min_task_groups=2)
        self.assertEqual(result["status"], "available")
        self.assertAlmostEqual(result["mean"], .25)  # task a mean 0, task b mean .5
        self.assertEqual(result, task_clustered_bootstrap(list(reversed(records)), "x", "y", seed=4, min_task_groups=2))
        with self.assertRaises(EvaluationError):
            task_clustered_bootstrap(records, "x", "y", seed=4, min_task_groups=None)


if __name__ == "__main__":
    unittest.main()
