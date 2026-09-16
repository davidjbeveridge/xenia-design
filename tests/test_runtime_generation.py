import hashlib
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))

from runtime.engine import Runtime
import runtime.generation as generation
from runtime.generation import GenerationError, _probe_media, accept_generation, request_generation


INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["images"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def stage(outputs):
    return {"schema_version": 1, "id": "generate", "deps": [], "inputs": ["brief.txt"], "execution_class": "host",
            "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": outputs,
            "checks": [], "status": "ready"}


def capability(provider="host.image"):
    return {"provider": provider, "media": ["image"], "installed": True, "authenticated": True, "tested": True,
            "evidence": {"checked_at": "2026-09-13", "reference_hash": "a" * 64}, "generation_authorized": True}


def spec(output="generated/asset.png", manifest="generated/asset.manifest.json"):
    return {"medium": "image", "provider": "host.image", "output": output, "manifest": manifest,
            "prompt": "A bounded synthetic reference image.", "seed": 7,
            "sources": [{"path": "brief.txt", "role": "art-direction"}],
            "rights": {"status": "owned", "evidence": "authored for this fixture"},
            "constraints": {"format": "png", "dimensions": [16, 12]}}


class GenerationTests(unittest.TestCase):
    def setup_run(self, root):
        (root / "brief.txt").write_text("fixture source", encoding="utf-8")
        run = Runtime(root, "r1")
        run.init(INTENT, [stage(["generated/asset.png", "generated/asset.manifest.json"])])
        return run

    def response(self, request, output):
        return {"completed": True, "packet_hash": request["packet_hash"], "output": "generated/asset.png",
                "output_hash": hashlib.sha256(output.read_bytes()).hexdigest(), "actual_provider": None,
                "provider_receipt": {"status": "completed", "reference_hash": "b" * 64}, "latency_ms": 12, "attempts": 1}

    def test_request_is_immutable_and_accepts_precreated_image_with_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root)
            first = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); output.write_bytes(b"fixture image")
            self.assertEqual(first, request_generation(run, "generate", spec(), capability()))
            with patch("runtime.generation._image_dimensions", return_value={"dimensions": [16, 12], "format": "png"}):
                accepted = accept_generation(run, "generate", self.response(first, output))
            self.assertEqual(accepted["status"], "passed")
            manifest = json.loads((root / "generated/asset.manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["actual_provider"], "unknown")
            self.assertEqual(manifest["sources"][0]["sha256"], hashlib.sha256((root / "brief.txt").read_bytes()).hexdigest())
            self.assertEqual(manifest["inspection"], "uninspected")

    def test_rejects_nested_malformed_values_as_generation_errors(self):
        cases = []
        malformed = spec(); malformed["medium"] = []; cases.append((malformed, capability()))
        malformed = spec(); malformed["constraints"] = {"format": [], "dimensions": [16, 12]}; cases.append((malformed, capability()))
        malformed = spec(); malformed["rights"] = {"status": [], "evidence": "fixture"}; cases.append((malformed, capability()))
        malformed_capability = capability(); malformed_capability["media"] = [{}]; cases.append((spec(), malformed_capability))
        for value, configured in cases:
            with self.subTest(value=value):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp); run = self.setup_run(root)
                    with self.assertRaises(GenerationError):
                        request_generation(run, "generate", value, configured)

    def test_rejects_jpeg_renamed_as_png_after_real_pillow_decode(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); request = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); Image.new("RGB", (16, 12), (1, 2, 3)).save(output, format="JPEG")
            with self.assertRaisesRegex(GenerationError, "image format"):
                accept_generation(run, "generate", self.response(request, output))
            self.assertFalse((root / "generated/asset.manifest.json").exists())

    def test_null_latency_remains_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); request = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); output.write_bytes(b"fixture image")
            response = self.response(request, output); response["latency_ms"] = None
            with patch("runtime.generation._image_dimensions", return_value={"dimensions": [16, 12], "format": "png"}):
                receipt = accept_generation(run, "generate", response)
            self.assertNotIn("latency_ms", receipt["timing"])

    def test_concurrent_accept_cannot_fail_the_winning_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); request = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); output.write_bytes(b"fixture image")
            response = self.response(request, output); entered, release = threading.Event(), threading.Event(); results = []
            original = generation._validate_output
            def blocked(*args):
                entered.set(); self.assertTrue(release.wait(2)); return original(*args)
            def first():
                with patch("runtime.generation._image_dimensions", return_value={"dimensions": [16, 12], "format": "png"}), patch("runtime.generation._validate_output", side_effect=blocked):
                    results.append(accept_generation(run, "generate", response))
            worker = threading.Thread(target=first); worker.start(); self.assertTrue(entered.wait(2))
            with self.assertRaisesRegex(GenerationError, "already running"):
                accept_generation(run, "generate", response)
            release.set(); worker.join(2)
            self.assertFalse(worker.is_alive()); self.assertEqual(results[0]["status"], "passed")
            self.assertEqual(run.status()["stages"][0]["status"], "passed")

    def test_rejects_existing_output_and_non_ready_or_unauthorized_capability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root)
            existing = root / "generated/asset.png"; existing.parent.mkdir(); existing.write_bytes(b"old")
            with self.assertRaisesRegex(GenerationError, "must be new"):
                request_generation(run, "generate", spec(), capability())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); denied = capability(); denied["generation_authorized"] = False
            with self.assertRaisesRegex(GenerationError, "authorized"):
                request_generation(run, "generate", spec(), denied)

    def test_accept_rejects_changed_source_and_mismatched_dimensions_without_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); request = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); output.write_bytes(b"fixture image")
            (root / "brief.txt").write_text("changed", encoding="utf-8")
            with patch("runtime.generation._image_dimensions", return_value={"dimensions": [16, 12], "format": "png"}):
                with self.assertRaisesRegex(GenerationError, "source changed"):
                    accept_generation(run, "generate", self.response(request, output))
            self.assertFalse((root / "generated/asset.manifest.json").exists())
            self.assertEqual(run.status()["stages"][0]["status"], "failed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); request = request_generation(run, "generate", spec(), capability())
            output = root / "generated/asset.png"; output.parent.mkdir(); output.write_bytes(b"fixture image")
            with patch("runtime.generation._image_dimensions", return_value={"dimensions": [10, 10], "format": "png"}):
                with self.assertRaisesRegex(GenerationError, "dimensions"):
                    accept_generation(run, "generate", self.response(request, output))
            self.assertFalse((root / "generated/asset.manifest.json").exists())

    def test_requires_exact_stage_outputs_and_preserves_unknown_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "brief.txt").write_text("fixture")
            run = Runtime(root, "r1"); run.init(INTENT, [stage(["generated/asset.png"])])
            with self.assertRaisesRegex(GenerationError, "stage outputs"):
                request_generation(run, "generate", spec(), capability())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = self.setup_run(root); unknown = spec(); unknown["seed"] = None
            request = request_generation(run, "generate", unknown, capability())
            self.assertEqual(request["packet"]["seed"], {"availability": "unavailable", "value": None})

    def test_video_acceptance_uses_ffprobe_dimensions_and_duration_constraints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "brief.txt").write_text("fixture source", encoding="utf-8")
            run = Runtime(root, "r1")
            intent = dict(INTENT, media=["video"])
            run.init(intent, [stage(["generated/clip.mp4", "generated/clip.manifest.json"])])
            video = {"medium": "video", "provider": "host.video", "output": "generated/clip.mp4", "manifest": "generated/clip.manifest.json",
                     "prompt": "A bounded synthetic motion study.", "seed": None,
                     "sources": [{"path": "brief.txt", "role": "motion brief"}],
                     "rights": {"status": "licensed", "evidence": "fixture license"},
                     "constraints": {"format": "mp4", "dimensions": [320, 180], "duration_seconds": [10, 15]}}
            video_capability = dict(capability("host.video"), media=["video"])
            request = request_generation(run, "generate", video, video_capability)
            output = root / "generated/clip.mp4"; output.parent.mkdir(); output.write_bytes(b"fixture video")
            response = {"completed": True, "packet_hash": request["packet_hash"], "output": "generated/clip.mp4",
                        "output_hash": hashlib.sha256(output.read_bytes()).hexdigest(), "actual_provider": "host.video.actual",
                        "provider_receipt": {"status": "completed", "reference_hash": "c" * 64}, "latency_ms": 12, "attempts": 1}
            with patch("runtime.generation._probe_media", return_value={"dimensions": [320, 180], "duration_seconds": 10.0, "format_names": ["mp4"]}):
                accepted = accept_generation(run, "generate", response)
            self.assertEqual(accepted["status"], "passed")
            manifest = json.loads((root / "generated/clip.manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["seed"], {"availability": "unavailable", "value": None})
            self.assertEqual(manifest["actual_provider"], "host.video.actual")

    def test_audio_duration_is_bounded_and_verified_before_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "brief.txt").write_text("fixture source", encoding="utf-8")
            run = Runtime(root, "r1")
            run.init(dict(INTENT, media=["audio"]), [stage(["generated/cue.wav", "generated/cue.manifest.json"])])
            audio = {"medium": "audio", "provider": "host.audio", "output": "generated/cue.wav", "manifest": "generated/cue.manifest.json",
                     "prompt": "A bounded synthetic audio cue.", "seed": 3,
                     "sources": [{"path": "brief.txt", "role": "cue brief"}],
                     "rights": {"status": "public-domain", "evidence": "fixture provenance"},
                     "constraints": {"format": "wav", "duration_seconds": [15, 30]}}
            audio_capability = dict(capability("host.audio"), media=["audio"])
            request = request_generation(run, "generate", audio, audio_capability)
            output = root / "generated/cue.wav"; output.parent.mkdir(); output.write_bytes(b"fixture audio")
            response = {"completed": True, "packet_hash": request["packet_hash"], "output": "generated/cue.wav",
                        "output_hash": hashlib.sha256(output.read_bytes()).hexdigest(), "actual_provider": None,
                        "provider_receipt": {"status": "completed", "reference_hash": "d" * 64}, "latency_ms": 12, "attempts": 1}
            with patch("runtime.generation._probe_media", return_value={"duration_seconds": 15.0, "format_names": ["wav"]}):
                self.assertEqual(accept_generation(run, "generate", response)["status"], "passed")
            self.assertEqual(json.loads((root / "generated/cue.manifest.json").read_text())["output"]["duration_seconds"], 15.0)

    def test_video_rejects_wrong_container_and_still_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "brief.txt").write_text("fixture source", encoding="utf-8")
            run = Runtime(root, "r1"); run.init(dict(INTENT, media=["video"]), [stage(["generated/clip.mp4", "generated/clip.manifest.json"])])
            video = {"medium": "video", "provider": "host.video", "output": "generated/clip.mp4", "manifest": "generated/clip.manifest.json",
                     "prompt": "A bounded synthetic motion study.", "seed": 2,
                     "sources": [{"path": "brief.txt", "role": "motion brief"}],
                     "rights": {"status": "owned", "evidence": "fixture"},
                     "constraints": {"format": "mp4", "dimensions": [320, 180], "duration_seconds": [10, 15]}}
            request = request_generation(run, "generate", video, dict(capability("host.video"), media=["video"]))
            output = root / "generated/clip.mp4"; output.parent.mkdir(); output.write_bytes(b"fixture video")
            response = {"completed": True, "packet_hash": request["packet_hash"], "output": "generated/clip.mp4",
                        "output_hash": hashlib.sha256(output.read_bytes()).hexdigest(), "actual_provider": None,
                        "provider_receipt": {"status": "completed", "reference_hash": "e" * 64}, "latency_ms": None, "attempts": 1}
            with patch("runtime.generation._probe_media", return_value={"dimensions": [320, 180], "duration_seconds": 10.0, "format_names": ["webm"]}):
                with self.assertRaisesRegex(GenerationError, "container format"):
                    accept_generation(run, "generate", response)
        probe = {"format": {"duration": "10", "format_name": "mov,mp4"}, "streams": [{"codec_type": "video", "width": 320, "height": 180}]}
        with patch("runtime.media.inspect_media", return_value={"probe": probe}), patch("runtime.generation._video_frame_count", return_value=1):
            with self.assertRaisesRegex(GenerationError, "still frame"):
                _probe_media(Path("fixture.mp4"), "video")


if __name__ == "__main__":
    unittest.main()
