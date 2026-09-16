import copy
import json
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "skills/xenia-design-director"))
from runtime.projections import (
    ProjectionError,
    build_projection,
    validate_canonical,
)


ROOT = pathlib.Path(__file__).parent / "fixtures" / "projections"


def load(name):
    return json.loads((ROOT / name).read_text())


class ProjectionTests(unittest.TestCase):
    def test_three_engineering_fixtures_replay_and_preserve_original(self):
        for name in ("assembly.json", "transformation.json", "decision.json"):
            fixture = load(name)
            original = copy.deepcopy(fixture["canonical"])
            out = build_projection(fixture["canonical"], fixture["topologies"][list(fixture["topologies"])[0]], fixture["themes"]["light"], fixture["scenarios"][list(fixture["scenarios"])[0]], production=True)
            self.assertEqual(fixture["canonical"], original)
            self.assertEqual(out, build_projection(fixture["canonical"], fixture["topologies"][list(fixture["topologies"])[0]], fixture["themes"]["light"], fixture["scenarios"][list(fixture["scenarios"])[0]], production=True))
            self.assertEqual(len(out["canonical_data_hash"]), 64)

    def test_theme_and_topology_switch_keep_data_hash(self):
        f = load("assembly.json")
        a = build_projection(f["canonical"], f["topologies"]["linear"], f["themes"]["light"], f["scenarios"]["complete"], production=True)
        b = build_projection(f["canonical"], f["topologies"]["stacked"], f["themes"]["dark"], f["scenarios"]["complete"], production=True)
        self.assertEqual(a["canonical_data_hash"], b["canonical_data_hash"])
        self.assertNotEqual(a["topology_hash"], b["topology_hash"])
        self.assertNotEqual(a["theme_hash"], b["theme_hash"])
        self.assertEqual(a["visible"], b["visible"])

    def test_scenario_subset_cannot_create_ids(self):
        f = load("assembly.json")
        bad = copy.deepcopy(f["scenarios"]["complete"])
        bad["entity_ids"].append("invented")
        with self.assertRaises(ProjectionError):
            build_projection(f["canonical"], f["topologies"]["linear"], f["themes"]["light"], bad)

    def test_reject_cross_layer_fields_and_changed_canonical_values(self):
        f = load("assembly.json")
        with self.assertRaises(ProjectionError):
            build_projection(f["canonical"], {**f["topologies"]["linear"], "label": "changed"}, f["themes"]["light"], f["scenarios"]["complete"])
        with self.assertRaises(ProjectionError):
            build_projection(f["canonical"], f["topologies"]["linear"], {**f["themes"]["light"], "entities": {"frame": "changed"}}, f["scenarios"]["complete"])

    def test_unknown_duplicate_and_unverified_claims_rejected(self):
        f = load("assembly.json")
        bad = copy.deepcopy(f["canonical"]); bad["entities"].append({"id": "frame", "type": "x", "label": "dup"})
        with self.assertRaises(ProjectionError): validate_canonical(bad)
        scenario = copy.deepcopy(f["scenarios"]["complete"]); scenario["claim_ids"] = ["missing"]
        with self.assertRaises(ProjectionError): build_projection(f["canonical"], f["topologies"]["linear"], f["themes"]["light"], scenario)
        unverified = copy.deepcopy(f["canonical"]); unverified["claims"][0]["status"] = "unverified"
        with self.assertRaises(ProjectionError): build_projection(unverified, f["topologies"]["linear"], f["themes"]["light"], f["scenarios"]["complete"], production=True)

    def test_changed_scenario_binding_dangling_edge_theme_and_nonfinite_rejected(self):
        f = load("assembly.json")
        changed = copy.deepcopy(f["scenarios"]["complete"]); changed["values"]["assembly-claim"]["source"] = "invented"
        with self.assertRaises(ProjectionError): build_projection(f["canonical"], f["topologies"]["linear"], f["themes"]["light"], changed)
        dangling = copy.deepcopy(f["scenarios"]["complete"]); dangling["entity_ids"] = ["frame"]
        with self.assertRaises(ProjectionError): build_projection(f["canonical"], f["topologies"]["linear"], f["themes"]["light"], dangling)
        with self.assertRaises(ProjectionError): build_projection(f["canonical"], f["topologies"]["linear"], {"name": "bad"}, f["scenarios"]["complete"])
        nonfinite = copy.deepcopy(f["canonical"]); nonfinite["entities"][0]["data"] = {"bad": math.nan}
        with self.assertRaises(ProjectionError): build_projection(nonfinite, f["topologies"]["linear"], f["themes"]["light"], f["scenarios"]["complete"])


if __name__ == "__main__":
    unittest.main()
