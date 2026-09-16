import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.web import capture_web_proof, serve_project


NODE = os.environ.get("XENIA_NODE") or shutil.which("node") or ""
MODULES = Path(os.environ.get("XENIA_NODE_MODULES_ROOT", Path(__file__).parents[1] / "node_modules")).resolve()


class WebAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "site"
        self.root.mkdir()
        (self.root / "index.html").write_text("""<!doctype html><style>
body { margin: 0; color: #aaa; background: white; }
.overflow { width: 900px; }
.target { position: fixed; left: 100px; top: 100px; width: 120px; height: 40px; }
.cover { position: fixed; left: 100px; top: 100px; width: 120px; height: 40px; z-index: 2; }
</style><button id=state onclick="document.body.dataset.state='clicked'">state</button><main class=overflow>Fixture with measured overflow</main><button id=target class=target>Covered</button><div class=cover>overlay</div><img src=missing.png alt=fixture><script>throw new Error('fixture runtime error')</script>""", encoding="utf-8")
        (self.root / "style.css").write_text("main { padding: 2px; }", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_invalid_paths_and_stale_destination_fail_closed(self):
        with self.assertRaises(ValueError):
            capture_web_proof(self.root, "../secret.html", Path(self.tmp.name) / "proof", dependency_files=[])
        stale = Path(self.tmp.name) / "stale"
        stale.mkdir(); (stale / "old.txt").write_text("old")
        with self.assertRaises(FileExistsError):
            capture_web_proof(self.root, "index.html", stale, dependency_files=[], node_path=NODE)
        with self.assertRaises(FileNotFoundError):
            capture_web_proof(self.root, "index.html", Path(self.tmp.name) / "missing-node", dependency_files=[], node_path="/definitely/missing/node")
        with self.assertRaisesRegex(FileNotFoundError, "playwright is unavailable"):
            capture_web_proof(self.root, "index.html", Path(self.tmp.name) / "missing-modules", dependency_files=[], node_path=NODE)

    def test_server_is_loopback_and_stops(self):
        with serve_project(self.root) as url:
            self.assertTrue(url.startswith("http://127.0.0.1:"))

    @unittest.skipUnless(Path(NODE).is_file() and Path("node_modules/playwright").is_dir(), "local Node/Playwright runtime unavailable")
    def test_real_capture_preserves_source_and_measures_fixture_defects(self):
        source = (self.root / "index.html").read_bytes()
        out = Path(self.tmp.name) / "proof"
        result = capture_web_proof(self.root, "index.html", out, dependency_files=["style.css"], node_path=NODE,
                                   node_modules_root=MODULES,
                                   viewports=[("390", 390, 900), ("1024", 1024, 900)],
                                   states=[{"name": "clicked", "actions": [{"type": "click", "selector": "#state"}]}])
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["inspection_status"], "uninspected")
        self.assertEqual((self.root / "index.html").read_bytes(), source)
        report = json.loads((out / "inspection.json").read_text())
        self.assertTrue(report["reports"])
        self.assertTrue(any(row["counts"]["horizontal_overflow_elements"] for row in report["reports"]))
        self.assertTrue(any(row["counts"]["low_contrast_text"] for row in report["reports"]))
        self.assertTrue(any(row["observations"]["runtime_errors"] for row in report["reports"]))
        self.assertTrue(any(row["observations"]["failed_assets"] for row in report["reports"]))
        self.assertTrue(any(row["evidence"]["occluded_interactive"] for row in report["reports"]))
        self.assertTrue(all(row["state"] == "clicked" and row["reduced_motion"] == "reduce" for row in report["reports"]))
        manifest = json.loads((out / "adapter-manifest.json").read_text())
        self.assertEqual(set(manifest["dependencies"]), {"index.html", "style.css"})
        self.assertEqual(manifest["inspection_status"], "uninspected")
        self.assertTrue(manifest["renderer"]["browser_version"])
        self.assertEqual(manifest["states"], [{"name": "clicked", "actions": [{"type": "click", "selector": "#state"}]}])

    def test_invalid_state_plan_fails_before_browser_execution(self):
        with self.assertRaises(ValueError):
            capture_web_proof(self.root, "index.html", Path(self.tmp.name) / "proof", dependency_files=[], node_path=NODE,
                              node_modules_root=MODULES,
                              states=[{"name": "bad", "actions": [{"type": "evaluate", "script": "alert(1)"}]}])


if __name__ == "__main__":
    unittest.main()
