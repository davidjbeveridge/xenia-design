import json
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.evidence import (build_contact_sheet, gate, matches_manifest,
                               normalize_web_inspection, register_evidence,
                               register_web_inspection, verify_evidence)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "src").mkdir()
        (self.root / "renders").mkdir()
        (self.root / "src/page.html").write_text("<main>source</main>")
        (self.root / "renders/shot.png").write_bytes(b"PNG")

    def tearDown(self):
        self.tmp.cleanup()

    def evidence(self, **extra):
        values = {"claim": "desktop render", "renderer": "playwright-1", "inspection_status": "passed"}
        values.update(extra)
        return register_evidence(self.root, source="src/page.html", artifact="renders/shot.png", medium="web", **values)

    def test_hashes_detect_stale_source_and_artifact(self):
        item = self.evidence()
        self.assertEqual(verify_evidence(self.root, item)["status"], "passed")
        (self.root / "src/page.html").write_text("changed")
        self.assertIn("source hash changed", verify_evidence(self.root, item)["reasons"])
        (self.root / "renders/shot.png").write_bytes(b"changed")
        self.assertIn("artifact hash changed", verify_evidence(self.root, item)["reasons"])

    def test_paths_and_uninspected_evidence_fail_closed(self):
        with self.assertRaises(ValueError):
            register_evidence(self.root, source="../secret", artifact="renders/shot.png", medium="web")
        item = self.evidence(inspection_status="uninspected")
        self.assertEqual(verify_evidence(self.root, item)["status"], "failed")

    def test_manifest_context_matching(self):
        item = self.evidence(manifest={"viewport": "desktop", "page": "home", "state": "open", "theme": "light", "reducedmotion": False, "renderer_version": "1"})
        self.assertTrue(matches_manifest(item, {"viewport": "desktop", "page": "home", "state": "open", "theme": "light", "reducedmotion": False, "renderer_version": "1"}))
        self.assertFalse(matches_manifest(item, {"viewport": "mobile"}))

    def test_selected_media_and_temporal_listening_are_independent(self):
        still = self.evidence()
        result = gate(self.root, [still], required={"selected_media": {"video": {"source": "movie.mp4", "preview": "renders/shot.png", "qa": ["timeline"]}}})
        self.assertEqual(result["status"], "failed")
        self.assertTrue(any("video" in reason for reason in result["reasons"]))

    def test_contact_sheet_escapes_paths_and_normalizes_report(self):
        item = self.evidence(claim='<unsafe>')
        sheet = build_contact_sheet(self.root, [item])
        self.assertIn("&lt;unsafe&gt;", sheet)
        report = {"reports": [{"name": "desktop", "counts": {"horizontal_overflow_elements": 1, "low_contrast_text": 0, "tiny_text": 2}, "document": {"horizontal_overflow_px": 3}, "evidence": {"unnamed_interactive": []}}]}
        result = normalize_web_inspection(report)
        self.assertEqual(result["defects"]["overflow"], ["desktop"])
        self.assertIn("occlusion", result["unsupported"])

    def test_gate_exposes_unsupported_checks_as_blocked(self):
        result = gate(self.root, [], required={"checks": ["occlusion"]})
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(result["unimplemented_checks"])

    def test_observed_occlusion_and_transport_failures_are_normalized_and_gate(self):
        report = {"reports": [{
            "name": "mobile", "counts": {"horizontal_overflow_elements": 0, "low_contrast_text": 0, "tiny_text": 0},
            "document": {"horizontal_overflow_px": 0},
            "evidence": {"unnamed_interactive": [], "occluded_interactive": [{"selector": "#buy"}]},
            "observations": {"runtime_errors": [{"type": "pageerror", "message": "fixture"}], "failed_assets": [{"url": "http://site/missing.png", "status": 404}]},
        }]}
        normalized = normalize_web_inspection(report)
        self.assertEqual(normalized["defects"]["occlusion"], ["mobile"])
        self.assertEqual(normalized["defects"]["failed_assets"], ["mobile"])
        self.assertTrue(normalized["available"]["occlusion"])
        (self.root / "renders/inspection.json").write_text(json.dumps(report))
        inspection = register_web_inspection(self.root, source="src/page.html", artifact="renders/inspection.json", report=report, renderer="playwright")
        self.assertEqual(gate(self.root, [inspection], required={"selected_media": ["web"], "checks": ["occlusion", "failed_assets", "errors"]})["status"], "failed")

    def test_declared_occlusion_without_measured_array_blocks(self):
        report = {"reports": [{"name": "desktop", "counts": {"horizontal_overflow_elements": 0, "low_contrast_text": 0, "tiny_text": 0}, "document": {"horizontal_overflow_px": 0}, "evidence": {"unnamed_interactive": []}}]}
        (self.root / "renders/inspection.json").write_text(json.dumps(report))
        inspection = register_web_inspection(self.root, source="src/page.html", artifact="renders/inspection.json", report=report, renderer="playwright")
        result = gate(self.root, [inspection], required={"selected_media": ["web"], "checks": ["occlusion"]})
        self.assertEqual(result["status"], "blocked")

    def test_gate_empty_and_missing_checks_fail_closed(self):
        self.assertEqual(gate(self.root, [], required={})["status"], "blocked")
        self.assertEqual(gate(self.root, [self.evidence()], required={"checks": ["overflow"]})["status"], "blocked")

    def test_failed_inspection_never_passes_and_bound_web_defects_are_evaluated(self):
        failed = self.evidence(inspection_status="failed")
        self.assertEqual(verify_evidence(self.root, failed)["status"], "failed")
        report = {"reports": [{"name": "desktop", "counts": {"horizontal_overflow_elements": 0, "low_contrast_text": 0, "tiny_text": 0}, "document": {"horizontal_overflow_px": 0}, "evidence": {"unnamed_interactive": []}}]}
        (self.root / "renders/inspection.json").write_text(json.dumps(report))
        inspection = register_web_inspection(self.root, source="src/page.html", artifact="renders/inspection.json", report=report, renderer="playwright")
        self.assertEqual(gate(self.root, [inspection], required={"selected_media": ["web"], "checks": ["overflow", "contrast", "fonts"]})["status"], "passed")

    def test_verified_is_strict_and_temporal_kind_is_required(self):
        with self.assertRaises(ValueError):
            register_evidence(self.root, source="src/page.html", artifact="renders/shot.png", medium="web", claim="x", renderer="r", inspection_status="passed", verified="false")
        still = self.evidence()
        result = gate(self.root, [dict(still, medium="video")], required={"selected_media": ["video"]})
        self.assertEqual(result["status"], "failed")


if __name__ == "__main__":
    unittest.main()
