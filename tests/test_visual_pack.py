import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "skills/xenia-visual-taste"
sys.path.insert(0, str(S / "scripts"))
from visual_pack import compile_pack, asset
from preference_head import fit, predict


class PackTests(unittest.TestCase):
    def test_cli_conditions_and_identity(self):
        d = S / "examples/demo"
        cmd = [sys.executable, str(S / "scripts/visual_pack.py"), str(d / "visual-pack.json"), str(d / "visual-brief.json")]
        response = subprocess.check_output(cmd)
        self.assertEqual(response, subprocess.check_output(cmd))
        a = json.loads(response)
        b = json.loads(subprocess.check_output(cmd + ["--condition", "source-only"]))
        self.assertFalse(a["missing_inputs"])
        self.assertEqual(len(a["requests"]), 2)
        for anchored, control in zip(a["requests"], b["requests"]):
            self.assertEqual(anchored["images"][0], control["images"][0])
            self.assertEqual([r["role"] for r in anchored["images"]], ["source", "shell", "components"])
            self.assertEqual(anchored["artifact_kind"], "concept_only")
            self.assertNotEqual(anchored["request_sha256"], control["request_sha256"])
            self.assertEqual(anchored["pack_sha256"], control["pack_sha256"])
        self.assertEqual(a["requests"][0]["images"][1:], a["requests"][1]["images"][1:])

    def test_pinned_contract_overrides_reference_and_rejects_draft_or_changed_bytes(self):
        import hashlib
        import shutil
        import tempfile
        d = S / "examples/demo"
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "demo"
            shutil.copytree(d, tmp)
            contract = tmp / "contract.json"
            spec = json.loads((S / "examples/consistency/style-contract.json").read_text())
            contract.write_text(json.dumps(spec))
            pack_path = tmp / "visual-pack.json"
            pack = json.loads(pack_path.read_text())
            pack["style_contract"] = {"revision": spec["revision"], "sha256": hashlib.sha256(contract.read_bytes()).hexdigest()}
            pack_path.write_text(json.dumps(pack))
            brief = tmp / "visual-brief.json"
            with self.assertRaisesRegex(ValueError, "pass it with"):
                compile_pack(pack_path, brief)
            result = compile_pack(pack_path, brief, written_spec=contract)
            self.assertEqual(result["requests"][0]["style_contract"], pack["style_contract"])
            self.assertIn("overrides any conflicting", result["requests"][0]["prompt"])
            self.assertIn("#173c3c", result["requests"][0]["prompt"])
            contract.write_text(json.dumps(spec) + " ")
            with self.assertRaisesRegex(ValueError, "pin the exact"):
                compile_pack(pack_path, brief, written_spec=contract)
            spec["status"] = "proposed"
            contract.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "approved contract"):
                compile_pack(pack_path, brief, written_spec=contract)

    def test_refuses_changed_or_uncleared_reference(self):
        d = S / "examples/demo"
        row = json.loads((d / "visual-pack.json").read_text())["references"][0]
        with self.assertRaisesRegex(ValueError, "changed"):
            asset(d, {**row, "sha256": "0" * 64})
        with self.assertRaisesRegex(ValueError, "not cleared"):
            asset(d, {**row, "rights": "reference-only"})

    def test_missing_surface_reported(self):
        d = S / "examples/demo"
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "brief.json"
            data = json.loads((d / "visual-brief.json").read_text())
            data["screens"][0]["states"].append("offline")
            path.write_text(json.dumps(data))
            result = compile_pack(d / "visual-pack.json", path)
            self.assertEqual(result["missing_inputs"], [{"screen": "paper-stop", "state": "offline", "viewport": "desktop"}])


class HeadTests(unittest.TestCase):
    def examples(self):
        row = lambda i, a, b, split, winner: {
            "a": a, "b": b, "split": split, "group": f"family-{i}", "winner": winner,
            "encoder": "unit-test-v1", "product_class": "dashboard", "pair_id": f"case-{i}",
            "source_rights": "owned", "label_origin": "human",
            "sha256_a": f"{2*i:064x}", "sha256_b": f"{2*i+1:064x}"
        }
        return [
            row(1, [1, 0], [0, 1], "train", "a"),
            row(2, [0, 1], [1, .1], "train", "b"),
            row(3, [1, .2], [.1, 1], "test", "a")
        ]

    def test_order_invariant_and_no_ship_assumption(self):
        rows = self.examples()
        head = fit(rows, "unit-test-v1", "dashboard")
        row = rows[-1]
        a = predict(head, row, .1)
        b = predict(head, {**row, "a": row["b"], "b": row["a"]}, .1)
        self.assertEqual((a["winner"], b["winner"]), ("a", "b"))
        self.assertAlmostEqual(a["margin"], -b["margin"])
        self.assertEqual(predict(head, row, 10)["winner"], "abstain")
        self.assertEqual((a["ship_a"], a["ship_b"]), ("unknown", "unknown"))
        self.assertEqual(head["training_pairs"], 2)

    def test_rejects_label_and_split_leakage(self):
        rows = self.examples()
        bad = deepcopy(rows)
        bad[-1]["sha256_a"] = bad[0]["sha256_b"]
        with self.assertRaisesRegex(ValueError, "Image leaks"):
            fit(bad, "unit-test-v1", "dashboard")
        bad = deepcopy(rows)
        bad[-1]["group"] = bad[0]["group"]
        with self.assertRaisesRegex(ValueError, "family leaks"):
            fit(bad, "unit-test-v1", "dashboard")
        bad = deepcopy(rows)
        bad[0]["label_origin"] = "model"
        with self.assertRaisesRegex(ValueError, "human decisions"):
            fit(bad, "unit-test-v1", "dashboard")
