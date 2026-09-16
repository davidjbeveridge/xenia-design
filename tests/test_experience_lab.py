import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/xenia-experience-lab/scripts/experiment_tool.py"


class ExperienceLabTests(unittest.TestCase):
    def call(self, *args, check=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_sample_reproducible_bounded_and_distinct_ids(self):
        space = json.dumps({"scale": {"min": 1, "max": 2}, "density": {"choices": ["low", "high"]}})
        first = json.loads(self.call("sample", "--seed", "7", "--count", "12", "--space", space).stdout)
        second = json.loads(self.call("sample", "--seed", "7", "--count", "12", "--space", space).stdout)
        self.assertEqual(first, second)
        self.assertEqual(len({item["id"] for item in first["experiments"]}), 12)
        self.assertTrue(all(1 <= item["parameters"]["scale"] <= 2 for item in first["experiments"]))
        self.assertTrue(all(item["parameters"]["density"] in {"low", "high"} for item in first["experiments"]))

    def test_malformed_space_and_count_fail(self):
        self.assertNotEqual(self.call("sample", "--space", '{"x":{"min":2,"max":1}}', check=False).returncode, 0)
        self.assertNotEqual(self.call("sample", "--space", '{"x":[]}', check=False).returncode, 0)
        self.assertNotEqual(self.call("sample", "--count", "1001", "--space", '{"x":[1]}', check=False).returncode, 0)
        self.assertNotEqual(self.call("sample", "--count", "2", "--space", '{"x":["only"]}', check=False).returncode, 0)
        self.assertNotEqual(self.call("sample", "--space", '{"x":[NaN, 1]}', check=False).returncode, 0)
        self.assertNotEqual(self.call("sample", "--space", '{"x":{"choices":["ok", Infinity]}}', check=False).returncode, 0)
        generated = json.loads(self.call("sample", "--count", "1", "--space", '{"x":[1]}').stdout)
        self.assertIsInstance(generated["seed"], int)

    def manifest(self):
        return {
            "render_seed": 4, "source_seed": 9, "parameters": {"scale": 1.2},
            "camera": {"x": 0}, "viewport": {"width": 800, "height": 600}, "time": 0,
            "scroll": 0, "input_trace": [], "interaction_state": "idle",
            "renderer": {"name": "test", "version": "1"},
            "protected_qualities": ["continuity"], "source": ["src.txt"],
            "assets": ["asset.bin"], "evidence": ["shot.png"],
        }

    def test_archive_is_snapshot_immutable_and_verify_detects_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            root, out = Path(temp) / "project", Path(temp) / "archives"
            root.mkdir()
            for name, data in (("src.txt", "before"), ("asset.bin", "asset"), ("shot.png", "evidence")):
                (root / name).write_text(data)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(self.manifest()))
            result = json.loads(self.call("archive", "--project", str(root), "--archive", str(out), "--name", "v1", "--manifest", str(manifest)).stdout)
            (root / "src.txt").write_text("after")
            archived = out / "v1"
            self.assertEqual((archived / "source/src.txt").read_text(), "before")
            self.assertTrue(json.loads(self.call("verify", str(archived)).stdout)["ok"])
            (archived / "source/src.txt").write_text("tampered")
            check = self.call("verify", str(archived), check=False)
            self.assertEqual(check.returncode, 1)
            self.assertFalse(json.loads(check.stdout)["ok"])
            self.assertNotEqual(self.call("archive", "--project", str(root), "--archive", str(out), "--name", "v1", "--manifest", str(manifest), check=False).returncode, 0)

    def test_archive_rejects_missing_state_and_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            root.mkdir()
            (root / "src.txt").write_text("x")
            bad = self.manifest()
            bad.pop("viewport")
            manifest = root / "bad.json"
            manifest.write_text(json.dumps(bad))
            result = self.call("archive", "--project", str(root), "--archive", str(Path(temp) / "a"), "--name", "v", "--manifest", str(manifest), check=False)
            self.assertNotEqual(result.returncode, 0)

            outside = root.parent / "outside"
            outside.mkdir()
            (root / "nested").symlink_to(outside, target_is_directory=True)
            unsafe = self.manifest()
            unsafe["source"] = ["nested/file.txt"]
            manifest.write_text(json.dumps(unsafe))
            result = self.call("archive", "--project", str(root), "--archive", str(Path(temp) / "c"), "--name", "v", "--manifest", str(manifest), check=False)
            self.assertNotEqual(result.returncode, 0)
            unsafe = self.manifest()
            unsafe["source"] = ["../outside"]
            manifest.write_text(json.dumps(unsafe))
            result = self.call("archive", "--project", str(root), "--archive", str(Path(temp) / "b"), "--name", "v", "--manifest", str(manifest), check=False)
            self.assertNotEqual(result.returncode, 0)
            outside.rmdir()

    def test_compare_requires_matching_capture_context_and_human_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            baseline, candidate = root / "baseline", root / "candidate"
            baseline.mkdir(); candidate.mkdir()
            first = self.manifest(); second = self.manifest(); second["time"] = 1
            (baseline / "manifest.json").write_text(json.dumps(first))
            (candidate / "manifest.json").write_text(json.dumps(second))
            result = self.call("compare", str(baseline), str(candidate), check=False)
            report = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            self.assertIn("time", report["mismatches"])
            self.assertTrue(report["review_required"])


if __name__ == "__main__":
    unittest.main()
