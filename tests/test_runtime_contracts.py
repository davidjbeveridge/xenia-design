import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))

from runtime.contracts import (
    canonical_hash,
    import_legacy,
    validate,
)


def intent():
    return {
        "schema_version": 1,
        "audience": "designers",
        "outcome": "make a clear choice",
        "ambition": "showcase",
        "identity_fidelity": "strict",
        "experience_freedom": "broad",
        "media": ["web"],
        "constraints": [],
        "claims": [],
        "preferences": {},
        "protected_strengths": ["clarity"],
        "representation_constraints": {},
    }


class RuntimeContractTests(unittest.TestCase):
    def test_direction_experiment_critic_round_trip_and_unknown_preservation(self):
        direction = {"schema_version": 1, "id": "d1", "objective": "compare options", "media": "web", "axes": {"topology": ["line", "grid"]}, "constraints": ["bounded"], "protected_strengths": ["clarity"], "data_hash": "a" * 64, "parent_hash": None, "status": "proposed", "future": {"keep": True}}
        self.assertIs(validate("Direction", direction), direction)
        experiment = {"schema_version": 1, "id": "x1", "direction_hash": "a" * 64, "seed": 4, "candidates": [{"id": "c1", "data_hash": "b" * 64}], "selected_ids": ["c1"], "status": "complete", "future": "preserve"}
        self.assertIs(validate("Experiment", experiment), experiment)
        critic = {"schema_version": 1, "id": "k1", "target_hash": "b" * 64, "round": 1, "evidence": [{"kind": "render", "artifact_hash": "c" * 64, "inspection_status": "passed"}], "decision": "stop", "inspection_status": "passed", "model_score": 0.99}
        self.assertIs(validate("Critic", critic), critic)

    def test_first_class_records_reject_bad_lineage_collections_and_fake_inspection(self):
        direction = {"schema_version": 1, "id": "d1", "objective": "x", "media": "web", "axes": {"x": ["a"]}, "constraints": [], "protected_strengths": [], "data_hash": "bad", "parent_hash": None, "status": "proposed"}
        with self.assertRaises(ValueError): validate("Direction", direction)
        experiment = {"schema_version": 1, "id": "x1", "direction_hash": "a" * 64, "seed": 1, "candidates": [{"id": "c1"}], "selected_ids": ["missing"], "status": "complete"}
        with self.assertRaises(ValueError): validate("Experiment", experiment)
        experiment["candidates"] = [{"id": "c1", "data_hash": "b" * 64}]
        experiment["selected_ids"] = [{}]
        with self.assertRaises(ValueError): validate("Experiment", experiment)
        critic = {"schema_version": 1, "id": "k1", "target_hash": "a" * 64, "round": 1, "evidence": [{"kind": "render", "artifact_hash": "b" * 64, "inspection_status": "uninspected"}], "decision": "stop", "inspection_status": "passed"}
        with self.assertRaisesRegex(ValueError, "all evidence"):
            validate("Critic", critic)
        critic["evidence"][0]["inspection_status"] = []
        with self.assertRaises(ValueError): validate("Critic", critic)
    def test_intent_round_trip_preserves_unknown_facts(self):
        value = intent()
        value["future_fact"] = {"source": "owner", "value": 3}
        self.assertIs(validate("Intent", value), value)
        self.assertEqual(value["future_fact"]["value"], 3)

    def test_stage_status_and_field_errors_are_actionable(self):
        with self.assertRaisesRegex(ValueError, "missing required field: deps"):
            validate("Stage", {"id": "brief"})
        with self.assertRaisesRegex(ValueError, "status must be one of"):
            validate("Stage", {"id": "brief", "deps": [], "inputs": [], "execution_class": "local", "budget": 1, "outputs": [], "checks": [], "status": "done"})

    def test_stage_rejects_bool_budget_and_duplicate_dependencies(self):
        stage = {"schema_version": 1, "id": "brief", "deps": ["a", "a"], "inputs": ["in.json"], "execution_class": "local", "budget": {"max_active_seconds": True, "max_attempts": 1}, "outputs": ["out.json"], "checks": ["valid"], "status": "pending"}
        with self.assertRaisesRegex(ValueError, "unique values"):
            validate("Stage", stage)
        stage["deps"] = ["a"]
        with self.assertRaisesRegex(ValueError, "positive finite number"):
            validate("Stage", stage)

    def test_intent_enforces_media_and_representation_fields(self):
        value = intent()
        value["media"] = ["web", "web"]
        with self.assertRaisesRegex(ValueError, "unique values"):
            validate("Intent", value)
        value["media"] = ["web"]
        value["representation_constraints"] = {"unknown": "nope"}
        with self.assertRaisesRegex(ValueError, "not an allowed field"):
            validate("Intent", value)

    def test_nonfinite_numbers_and_non_json_types_fail(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            canonical_hash({"score": math.nan})
        with self.assertRaisesRegex(ValueError, "invalid JSON type"):
            canonical_hash({"values": (1, 2)})

    def test_unknown_evidence_cannot_be_verified(self):
        value = {"schema_version": 1, "id": "e1", "kind": "render", "source": "capture.png", "claim": "visible", "artifact": "capture.png", "source_hash": "a" * 64, "artifact_hash": "a" * 64, "medium": "web", "renderer": "playwright", "inspection_status": "uninspected", "verified": True}
        with self.assertRaisesRegex(ValueError, "inspection_status='passed'"):
            validate("Evidence", value)
        value["inspection_status"] = "passed"
        self.assertIs(validate("Evidence", value), value)

    def test_legacy_import_keeps_original_and_unknowns(self):
        legacy = {"id": "old", "claim": "fact", "old_field": {"keep": True}}
        result = import_legacy("Evidence", legacy)
        self.assertEqual(result["original"]["old_field"], legacy["old_field"])
        self.assertFalse(result["valid"])
        self.assertTrue(result["validation_errors"])
        self.assertEqual(legacy, {"id": "old", "claim": "fact", "old_field": {"keep": True}})

    def test_hash_is_order_independent(self):
        self.assertEqual(canonical_hash({"b": 2, "a": 1}), canonical_hash({"a": 1, "b": 2}))


if __name__ == "__main__":
    unittest.main()
