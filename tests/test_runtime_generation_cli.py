import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]
DIRECTOR = ROOT / "skills" / "xenia-design-director"
CLI = DIRECTOR / "scripts" / "xenia.py"

INTENT = {"schema_version": 1, "audience": "users", "outcome": "generated image", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["images"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def stage():
    return {"schema_version": 1, "id": "generate", "deps": [], "inputs": ["brief.txt"], "execution_class": "host",
            "budget": {"max_active_seconds": 30, "max_attempts": 2},
            "outputs": ["generated/asset.png", "generated/asset.manifest.json"], "checks": [], "status": "ready"}


def capability():
    return {"provider": "host.image", "media": ["image"], "installed": True, "authenticated": True, "tested": True,
            "generation_authorized": True,
            "evidence": {"checked_at": "2026-09-13", "reference_hash": "a" * 64}}


def spec():
    return {"medium": "image", "provider": "host.image", "output": "generated/asset.png",
            "manifest": "generated/asset.manifest.json", "prompt": "A bounded fixture image.", "seed": 7,
            "sources": [{"path": "brief.txt", "role": "art direction"}],
            "rights": {"status": "owned", "evidence": "fixture source"},
            "constraints": {"format": "png", "dimensions": [16, 12]}}


class GenerationCliTests(unittest.TestCase):
    def command(self, root, *args):
        return subprocess.run([sys.executable, str(CLI), "--project", str(root), "--run-id", "r1", "--json", *args],
                              capture_output=True, text=True)

    def setup(self, root):
        root.joinpath("brief.txt").write_text("fixture art direction", encoding="utf-8")
        init = root / "init.json"; init.write_text(json.dumps({"intent": INTENT, "stages": [stage()]}), encoding="utf-8")
        self.assertEqual(self.command(root, "init", str(init)).returncode, 0)
        spec_path = root / "spec.json"; spec_path.write_text(json.dumps(spec()), encoding="utf-8")
        capability_path = root / "capability.json"; capability_path.write_text(json.dumps(capability()), encoding="utf-8")
        return spec_path, capability_path

    def test_request_is_pending_without_dispatch_then_accepts_real_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); spec_path, capability_path = self.setup(root)
            requested = self.command(root, "generation-request", "generate", str(spec_path), str(capability_path))
            self.assertEqual(requested.returncode, 0, requested.stdout + requested.stderr)
            request = json.loads(requested.stdout)
            self.assertEqual(request["routing"]["route"], "host-tool")
            self.assertFalse(root.joinpath("generated/asset.png").exists())

            from PIL import Image
            output = root / "generated" / "asset.png"; output.parent.mkdir()
            Image.new("RGB", (16, 12), (12, 34, 56)).save(output, format="PNG")
            response = {"completed": True, "packet_hash": request["packet_hash"], "output": "generated/asset.png",
                        "output_hash": hashlib.sha256(output.read_bytes()).hexdigest(), "actual_provider": "host.image.fixture",
                        "provider_receipt": {"status": "completed", "reference_hash": "b" * 64}, "latency_ms": 12, "attempts": 1}
            response_path = root / "response.json"; response_path.write_text(json.dumps(response), encoding="utf-8")
            accepted = self.command(root, "generation-accept", "generate", str(response_path))
            self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
            receipt = json.loads(accepted.stdout); self.assertEqual(receipt["status"], "passed")
            manifest = json.loads(root.joinpath("generated/asset.manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["capability"]["evidence"]["reference_hash"], "a" * 64)
            self.assertEqual(manifest["output"]["dimensions"], [16, 12])

    def test_invalid_known_result_returns_nonzero_and_finalizes_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); spec_path, capability_path = self.setup(root)
            request = json.loads(self.command(root, "generation-request", "generate", str(spec_path), str(capability_path)).stdout)
            bad = root / "bad-response.json"
            bad.write_text(json.dumps({"completed": True, "packet_hash": request["packet_hash"], "output": "wrong.png",
                                       "output_hash": "0" * 64, "actual_provider": None,
                                       "provider_receipt": {"status": "completed", "reference_hash": "b" * 64},
                                       "latency_ms": 1, "attempts": 1}), encoding="utf-8")
            failed = self.command(root, "generation-accept", "generate", str(bad))
            self.assertEqual(failed.returncode, 2)
            self.assertIn("declared output", json.loads(failed.stdout)["error"])
            status = self.command(root, "status")
            self.assertEqual(json.loads(status.stdout)["stages"][0]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
