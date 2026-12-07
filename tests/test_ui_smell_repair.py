import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "skills" / "xenia-ai-tell-audit"
SPEC = importlib.util.spec_from_file_location("ui_smell_scan_source", AUDIT / "scripts" / "scan_source.py")
scanner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = scanner
SPEC.loader.exec_module(scanner)


class UISmellRepairTests(unittest.TestCase):
    def test_candidate_coverage(self):
        cases = {
            "eyebrow": '<p class="eyebrow">01 // SETTINGS</p>',
            "implementation-copy": '<h1>Built with Hugo</h1>',
            "status": '<span>VERIFIED</span>',
            "default-violet": 'button {color: #6366f1;}',
            "card-structure": '<div class="card-notch"></div>',
            "emoji": '<h2>🚀 Speed</h2>',
            "slogan": "<p>It's not just a dashboard</p>",
            "countertrend": 'body {font-family: Fraunces;}',
        }
        config = scanner.load_config(AUDIT / "assets" / "signals.json")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.html"
            for suffix, sample in cases.items():
                with self.subTest(suffix=suffix):
                    path.write_text(sample, encoding="utf-8")
                    report = scanner.scan(path, config, 10)
                    self.assertIn("ui-smell-" + suffix, {s["id"] for s in report["signals"]})
                    self.assertEqual(report["authorship_inference"], "not-performed")
            path.write_text("<h1>Projects</h1><button>New project</button>", encoding="utf-8")
            report = scanner.scan(path, config, 10)
            self.assertFalse(any(s["id"].startswith("ui-smell-") for s in report["signals"]))

    def test_installer_routing(self):
        manifest = json.loads((ROOT / "manifest.json").read_text())
        name = "xenia-ui-smell-repair"
        self.assertIn(name, manifest["skills"])
        self.assertIn(name, manifest["dependencies"]["xenia-design-director"])
        self.assertIn("xenia-ai-tell-audit", manifest["dependencies"][name])
        self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
