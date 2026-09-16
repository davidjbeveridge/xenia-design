import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).parents[1] / "skills" / "xenia-design-director"
sys.path.insert(0, str(RUNTIME))
from runtime.contracts import migrate_legacy


class RuntimeMigrationTests(unittest.TestCase):
    def test_provider_migration_preserves_original_and_remains_unverified(self):
        legacy = {"providers": {"image": "legacy-image", "music": "legacy-music", "unknown": "keep"},
                  "provider_meta": {"image": {"status": "preferred"}}, "unrelated": True}
        source_hash = hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest()
        receipt = migrate_legacy("ProviderState", legacy, source_hash=source_hash)
        self.assertEqual(receipt["migration_status"], "converted")
        self.assertEqual(receipt["converted"]["providers"], {"image": "legacy-image", "music": "legacy-music"})
        self.assertEqual(receipt["original"], legacy)
        self.assertEqual(receipt["proof_status"], "unverified")
        self.assertTrue(receipt["conversion_warnings"])

    def test_evidence_is_preserved_without_becoming_proof(self):
        receipt = migrate_legacy("Evidence", {"claim": "old proof"}, source_hash="a" * 64)
        self.assertEqual(receipt["migration_status"], "preserved_only")
        self.assertIsNone(receipt["converted"])
        self.assertEqual(receipt["proof_status"], "unverified")
        runbook = migrate_legacy("Runbook", {"route": ["critic"]}, source_hash="b" * 64)
        self.assertIsNone(runbook["converted"])
        self.assertIn("no safe automatic mapping", runbook["conversion_warnings"][0])

    def test_cli_writes_new_hash_bound_receipt_only_in_migrations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / "legacy-providers.json"
            original = '{"image":"legacy-image","unknown":"kept"}\n'
            source.write_text(original, encoding="utf-8")
            output = ".visual-design/migrations/providers-v1.json"
            command = [sys.executable, str(RUNTIME / "scripts" / "xenia.py"), "--project", tmp, "--json",
                       "import-legacy", "ProviderState", source.name, output]
            first = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            result = json.loads(first.stdout); self.assertEqual(result["proof_status"], "unverified")
            receipt_path = root / output; receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["source_hash"], hashlib.sha256(original.encode()).hexdigest())
            self.assertEqual(receipt["original"], json.loads(original))
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            second = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(second.returncode, 2)
            self.assertIn("overwrite", second.stdout)
            outside = subprocess.run(command[:-1] + ["receipt.json"], capture_output=True, text=True)
            self.assertEqual(outside.returncode, 2)
            self.assertIn("migrations", outside.stdout)


if __name__ == "__main__":
    unittest.main()
