import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/xenia-ambition-amplifier/scripts/sample_references.py"


class ReferenceSamplerTests(unittest.TestCase):
    def call(self, *args, check=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_corpus_has_fifty_cards_and_provenance(self):
        corpus = json.loads((ROOT / "skills/xenia-ambition-amplifier/assets/reference-corpus.json").read_text())
        self.assertEqual(len(corpus["cards"]), 50)
        self.assertEqual(corpus["cards"][0]["title"], "Get the Glass")
        self.assertEqual(corpus["cards"][0]["source"], "https://www.behance.net/gallery/28944785/Get-the-Glass")
        self.assertEqual(corpus["cards"][-1]["title"], "In Pieces: 30 Species, 30 Pieces")
        self.assertEqual(corpus["cards"][-1]["source"], "https://www.smashingmagazine.com/2015/06/the-making-of-in-pieces/")
        self.assertFalse(corpus["provenance"]["independently_verified"])
        self.assertFalse(corpus["provenance"]["audio_auditioned"])

    def test_seed_reproducibility_uniqueness_and_unprimed_branch(self):
        one = json.loads(self.call("--seed", "xenia", "--count", "12").stdout)
        two = json.loads(self.call("--seed", "xenia", "--count", "12").stdout)
        self.assertEqual(one, two)
        self.assertEqual(len({card["id"] for card in one["references"]}), 12)
        self.assertTrue(one["unprimed_branch"]["required"])
        self.assertFalse(one["provenance"]["independently_verified"])
        self.assertEqual(one["sampler_schema"], "1.1")
        self.assertEqual(len({card["category"] for card in one["references"]}), 12)
        self.assertGreater(len({card["era"] for card in one["references"]}), 1)
        self.assertEqual(len(one["provenance"]["cards_sha256"]), 64)

    def test_sampler_balances_a_synthetic_corpus_and_rejects_malformed_cards(self):
        spec = importlib.util.spec_from_file_location("reference_sampler", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cards = [
            {"id": str(i), "title": "t", "source": "https://example.com", "mechanisms": ["m"],
             "transfer_principle": "p", "caution": "c", "era": str(i % 2),
             "category": str(i % 3), "studio_group": str(i % 4)}
            for i in range(12)
        ]
        selected = module.sample(cards, "synthetic", 8)["references"]
        self.assertGreater(len({card["studio_group"] for card in selected}), 1)
        self.assertGreater(len({card["category"] for card in selected}), 1)
        original_digest = module.sample(cards, "synthetic", 1)["provenance"]["cards_sha256"]
        changed = [dict(card) for card in cards]
        changed[0]["title"] = "changed"
        changed_digest = module.sample(changed, "synthetic", 1)["provenance"]["cards_sha256"]
        self.assertNotEqual(original_digest, changed_digest)
        with tempfile.TemporaryDirectory() as temp:
            malformed = Path(temp) / "bad.json"
            malformed.write_text('{"cards":[{"id":"x"}]}')
            with self.assertRaises(ValueError):
                module.load_corpus(malformed)

    def test_rejects_invalid_count_and_existing_output(self):
        self.assertNotEqual(self.call("--seed", "x", "--count", "0", check=False).returncode, 0)
        self.assertNotEqual(self.call("--seed", "x", "--count", "51", check=False).returncode, 0)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "sample.json"
            output.write_text("keep")
            result = self.call("--seed", "x", "--out", str(output), check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
