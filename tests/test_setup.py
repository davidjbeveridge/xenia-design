import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/xenia-project-setup/scripts/setup_tool.py"


class SetupTests(unittest.TestCase):
    def call(self, root: Path, *args: str, check: bool = True):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, text=True, capture_output=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_init_check_and_idempotency_preserve_system(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            system = root / "VISUAL_DESIGN_SYSTEM.md"
            system.write_text("# Canonical\ncustom", encoding="utf-8")
            first = json.loads(self.call(root, "init", str(root), "--name", "Demo", "--purpose", "artifact").stdout)
            before = (root / ".visual-design/project.json").read_bytes()
            second = json.loads(self.call(root, "init", str(root), "--name", "Changed", "--purpose", "campaign").stdout)
            self.assertEqual(first["status"], "created")
            self.assertEqual(second["status"], "already_present")
            self.assertEqual(before, (root / ".visual-design/project.json").read_bytes())
            data = json.loads((root / ".visual-design/project.json").read_text())
            self.assertEqual(data["canonical_system"], "VISUAL_DESIGN_SYSTEM.md")
            self.assertEqual(self.call(root, "check", str(root)).returncode, 0)
            self.assertIn("requires_auth_and_cost_approval", json.dumps(data))

    def test_malformed_and_broken_reference_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / ".visual-design"
            config.mkdir()
            (config / "project.json").write_text('{"schema_version": 1, "canonical_system": "missing.md", "project": {}}', encoding="utf-8")
            result = self.call(root, "check", str(root), check=False)
            report = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(any("broken canonical" in error for error in report["errors"]))

    def test_malformed_json_is_structural_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / ".visual-design"
            config.mkdir()
            (config / "project.json").write_text("{not json", encoding="utf-8")
            (root / "DESIGN_PROJECT.md").write_text("# existing", encoding="utf-8")
            report = json.loads(self.call(root, "check", str(root), check=False).stdout)
            self.assertFalse(report["ok"])
            self.assertTrue(any("invalid JSON" in error for error in report["errors"]))

    def test_dangling_symlink_and_symlink_ancestor_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".visual-design").symlink_to(root / "missing-directory", target_is_directory=True)
            result = self.call(root, "init", str(root), "--name", "Unsafe", "--purpose", "artifact", check=False)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / "DESIGN_PROJECT.md").exists())

    def test_partial_setup_and_directory_targets_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            visual = root / ".visual-design"
            visual.mkdir()
            project_json = visual / "project.json"
            project_json.write_text("custom", encoding="utf-8")
            result = self.call(root, "init", str(root), "--name", "Demo", "--purpose", "artifact", check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(project_json.read_text(), "custom")
            (root / "DESIGN_PROJECT.md").mkdir()
            result = self.call(root, "init", str(root), "--name", "Demo", "--purpose", "artifact", check=False)
            self.assertEqual(result.returncode, 2)

    def test_provider_override_missing_reference_and_pending_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = {
                "schema_version": 1,
                "project": {"provider_override_link": ".visual-design/providers.json"},
                "decisions": {"open": ["modalities"], "deferred": []},
                "status": {"installed": "unknown", "authenticated": "unknown", "tested": "unknown"},
            }
            (root / ".visual-design").mkdir()
            (root / ".visual-design/project.json").write_text(json.dumps(data), encoding="utf-8")
            (root / "DESIGN_PROJECT.md").write_text("# project", encoding="utf-8")
            report = json.loads(self.call(root, "check", str(root), check=False).stdout)
            self.assertEqual(report["setup"]["status"], "needs-decisions")
            self.assertIn("modalities", report["setup"]["pending_decisions"])
            self.assertTrue(any("provider_override_link" in error for error in report["errors"]))

    def test_explicit_canonical_system_is_validated_and_persisted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "BRAND.md").write_text("# Brand", encoding="utf-8")
            result = self.call(root, "init", str(root), "--name", "Brand", "--purpose", "system", "--canonical-system", "BRAND.md")
            self.assertEqual(json.loads(result.stdout)["status"], "created")
            data = json.loads((root / ".visual-design/project.json").read_text())
            self.assertEqual(data["canonical_system"], "BRAND.md")

    def test_invalid_canonical_system_fails_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for reference in ("missing.md", "../outside.md", str(root / "absolute.md")):
                result = self.call(root, "init", str(root), "--name", "Unsafe", "--purpose", "artifact", "--canonical-system", reference, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertFalse((root / ".visual-design/project.json").exists())
                self.assertFalse((root / "DESIGN_PROJECT.md").exists())

    def test_symlink_target_is_rejected_without_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            outside = Path(temp).parent / (root.name + "-outside")
            outside.mkdir()
            self.addCleanup(lambda: outside.rmdir())
            (root / ".visual-design").symlink_to(outside, target_is_directory=True)
            result = self.call(root, "init", str(root), "--name", "Unsafe", "--purpose", "system", check=False)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((outside / "project.json").exists())

    def test_inspect_is_read_only_and_reports_known_tools(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "package.json").write_text("{}", encoding="utf-8")
            result = json.loads(self.call(root, "inspect", str(root)).stdout)
            self.assertIn("package.json", result["manifests"])
            self.assertIn("node", result["executables"])
            self.assertFalse((root / ".visual-design").exists())


if __name__ == "__main__":
    unittest.main()
