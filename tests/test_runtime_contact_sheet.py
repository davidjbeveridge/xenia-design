import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.contact_sheet import ContactSheetError, create_contact_sheet
from runtime.evidence import register_evidence


class ContactSheetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "src").mkdir(); (self.root / "renders").mkdir()
        (self.root / "src/page.html").write_text("<main>same source</main>")
        Image.new("RGB", (80, 40), (230, 20, 30)).save(self.root / "renders/baseline.png")
        Image.new("RGB", (40, 80), (20, 30, 230)).save(self.root / "renders/candidate.png")
        self.manifest = {"viewport": "desktop", "page": "home", "state": "ready", "theme": "light", "reducedmotion": False}

    def tearDown(self):
        self.tmp.cleanup()

    def pair(self):
        baseline = register_evidence(self.root, source="src/page.html", artifact="renders/baseline.png", medium="web", renderer="fixture", inspection_status="uninspected", manifest=self.manifest)
        candidate = register_evidence(self.root, source="src/page.html", artifact="renders/candidate.png", medium="web", renderer="fixture", inspection_status="uninspected", manifest=self.manifest)
        baseline["comparison_role"] = "baseline"; candidate["comparison_role"] = "candidate"
        return [baseline, candidate]

    def test_real_pngs_preserve_pixels_have_labels_and_uninspected_receipt(self):
        result = create_contact_sheet(self.root, self.pair(), self.manifest, "sheets/pair.png")
        self.assertEqual(result["status"], "uninspected")
        output, receipt = self.root / result["output"], self.root / result["receipt"]
        self.assertTrue(output.is_file()); self.assertTrue(receipt.is_file())
        with Image.open(output) as image:
            self.assertEqual(image.size, (2472, 984))
            self.assertEqual(image.convert("RGB").getpixel((584, 490)), (230, 20, 30))
            self.assertEqual(image.convert("RGB").getpixel((1828, 470)), (20, 30, 230))
            label_area = image.convert("RGB").crop((24, 24, 160, 55))
            self.assertIsNotNone(ImageChops.difference(label_area, Image.new("RGB", label_area.size, "white")).getbbox())
        saved = json.loads(receipt.read_text())
        self.assertEqual(saved["status"], "uninspected")
        self.assertEqual(saved["quality_status"], "uninspected")
        self.assertEqual(saved["manifest"], self.manifest)
        self.assertEqual([item["role"] for item in saved["pair"]], ["baseline", "candidate"])

    def test_context_source_freshness_malformed_and_symlink_inputs_reject(self):
        pair = self.pair()
        changed = [dict(pair[0]), dict(pair[1])]
        changed[1]["theme"] = "dark"
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, changed, self.manifest, "sheets/theme.png")
        (self.root / "src/page.html").write_text("stale")
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, pair, self.manifest, "sheets/stale.png")
        (self.root / "src/page.html").write_text("<main>same source</main>")
        (self.root / "renders/candidate.png").write_text("not an image")
        bad = self.pair()
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, bad, self.manifest, "sheets/bad.png")
        Image.new("RGB", (40, 80), (20, 30, 230)).save(self.root / "renders/candidate.png")
        linked = self.pair()
        (self.root / "renders/link.png").symlink_to("baseline.png")
        linked[0] = dict(linked[0], artifact="renders/link.png", artifact_hash=linked[0]["artifact_hash"])
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, linked, self.manifest, "sheets/link.png")

    def test_exact_pair_and_fresh_output_are_required(self):
        pair = self.pair()
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, pair + [dict(pair[0])], self.manifest, "sheets/three.png")
        create_contact_sheet(self.root, pair, self.manifest, "sheets/pair.png")
        with self.assertRaises(ContactSheetError): create_contact_sheet(self.root, pair, self.manifest, "sheets/pair.png")

    def test_cli_writes_uninspected_sheet(self):
        evidence, manifest = self.root / "evidence.json", self.root / "manifest.json"
        evidence.write_text(json.dumps(self.pair())); manifest.write_text(json.dumps(self.manifest))
        cli = Path(__file__).parents[1] / "skills" / "xenia-design-director" / "scripts" / "xenia.py"
        completed = subprocess.run([sys.executable, str(cli), "--project", str(self.root), "--json", "contact-sheet", str(evidence), str(manifest), "sheets/cli.png"], text=True, capture_output=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["status"], "uninspected")


if __name__ == "__main__":
    unittest.main()
