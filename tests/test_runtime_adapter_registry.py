import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).parents[1] / "skills" / "xenia-design-director"
NODE_MODULES = Path(os.environ.get("XENIA_NODE_MODULES_ROOT", Path(__file__).parents[1] / "node_modules")).resolve()
NODE = Path(os.environ.get("XENIA_NODE") or shutil.which("node") or "")
sys.path.insert(0, str(RUNTIME))
from runtime.adapter_registry import register_adapter_actions
from runtime.media import image_family_recipe, video_frames_recipe
from runtime.engine import Runtime


INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["documents"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def stage(action, inputs, outputs, checks):
    return {"schema_version": 1, "id": action, "deps": [], "inputs": inputs, "execution_class": "deterministic",
            "budget": {"max_active_seconds": 60, "max_attempts": 1}, "outputs": outputs,
            "checks": checks, "status": "ready"}


class AdapterRegistryTests(unittest.TestCase):
    def test_unsupported_check_and_undeclared_source_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "spec.json").write_text(json.dumps({"title": "T", "intro": "I", "sections": []}))
            run = Runtime(root, "r1"); register_adapter_actions(run, {"docx_capability": True})
            current = stage("docx-create", ["spec.json"], ["out.docx"], ["unsupported"])
            run.init(INTENT, [current])
            with self.assertRaises(ValueError): run.execute("docx-create", "docx-create", {"spec": "missing.json"})
            self.assertFalse((root / "out.docx").exists())

    @unittest.skipUnless(importlib.util.find_spec("docx"), "python-docx unavailable")
    def test_docx_create_is_real_editable_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = {"title": "Title", "intro": "Intro", "sections": [{"type": "table", "headers": ["A"], "rows": [["B"]]}]}
            (root / "spec.json").write_text(json.dumps(spec))
            run = Runtime(root, "r1"); register_adapter_actions(run, {"docx_capability": True})
            run.init(INTENT, [stage("docx-create", ["spec.json"], ["out.docx"], ["docx-editable"])])
            receipt = run.execute("docx-create", "docx-create", {"spec": "spec.json"})
            self.assertEqual(receipt["result"]["trusted_action"], "docx-create")
            self.assertTrue((root / "out.docx").is_file())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe unavailable")
    def test_media_runtime_receipt_is_real_and_reusable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([shutil.which("ffmpeg"), "-nostdin", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.2", str(root / "in.wav")], check=True, capture_output=True)
            recipe = {"schema_version": 1, "transform": "audio_normalize_fade", "source": "in.wav", "output": "out.wav",
                      "source_hash": __import__("hashlib").sha256((root / "in.wav").read_bytes()).hexdigest(),
                      "params": {"duration": 0.2, "fade_in": 0.01, "fade_out": 0.01},
                      "rights": {"status": "owned"}, "inspection": "uninspected"}
            (root / "recipe.json").write_text(json.dumps(recipe))
            run = Runtime(root, "r1"); register_adapter_actions(run)
            run.init(INTENT, [stage("media-transform", ["in.wav", "recipe.json"], ["out.wav"], ["media-hash-probe"])])
            first = run.execute("media-transform", "media-transform", {"recipe": "recipe.json"})
            self.assertEqual(first["status"], "passed")
            self.assertEqual(run.status()["stages"][0]["status"], "passed")
            second = run.execute("media-transform", "media-transform", {"recipe": "recipe.json"})
            self.assertEqual(second["id"], first["id"])

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow unavailable")
    def test_image_family_receipt_has_exact_outputs_and_stales_on_source_change(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "in").mkdir()
            Image.new("RGB", (100, 60), (20, 30, 40)).save(root / "in" / "source.png")
            recipe = image_family_recipe(root, "in/source.png", {"wide": "out/wide.png", "square": "out/square.png"}, {"status": "owned"}, crops={"wide": {"size": [80, 40], "focal": [.5, .5]}, "square": {"size": [32, 32], "focal": [.2, .8]}})
            (root / "recipe.json").write_text(json.dumps(recipe))
            run = Runtime(root, "r1"); register_adapter_actions(run)
            outputs = ["out/wide.png", "out/square.png"]
            run.init(INTENT, [stage("media-transform", ["recipe.json", "in/source.png"], outputs, ["image-family-integrity"])])
            first = run.execute("media-transform", "media-transform", {"recipe": "recipe.json"})
            self.assertEqual(first["status"], "passed")
            self.assertEqual(set(first["result"]["outputs"]), set(outputs))
            self.assertEqual(run.execute("media-transform", "media-transform", {"recipe": "recipe.json"})["id"], first["id"])
            Image.new("RGB", (100, 60), (99, 30, 40)).save(root / "in" / "source.png")
            self.assertEqual(run.status()["stages"][0]["status"], "stale")

    @unittest.skipUnless(importlib.util.find_spec("PIL") and shutil.which("ffmpeg") and shutil.which("ffprobe"), "Pillow/ffmpeg/ffprobe unavailable")
    def test_ordered_frames_have_exact_inputs_and_stale_when_a_frame_changes(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "frames").mkdir()
            Image.new("RGB", (32, 32), (20, 30, 40)).save(root / "frames" / "one.png")
            Image.new("RGB", (32, 32), (40, 30, 20)).save(root / "frames" / "two.png")
            recipe = video_frames_recipe(root, ["frames/one.png", "frames/two.png"], "out/ordered.mp4", {"status": "owned"}, fps=10, duration=.2)
            (root / "recipe.json").write_text(json.dumps(recipe))
            run = Runtime(root, "r1"); register_adapter_actions(run)
            run.init(INTENT, [stage("media-transform", ["recipe.json", "frames/one.png", "frames/two.png"], ["out/ordered.mp4"], ["media-hash-probe"])])
            self.assertEqual(run.execute("media-transform", "media-transform", {"recipe": "recipe.json"})["status"], "passed")
            Image.new("RGB", (32, 32), (40, 90, 20)).save(root / "frames" / "two.png")
            self.assertEqual(run.status()["stages"][0]["status"], "stale")

    @unittest.skipUnless(NODE.is_file() and importlib.util.find_spec("PIL") and (NODE_MODULES / "@oai" / "artifact-tool" / "package.json").is_file(), "Node/Pillow/@oai/artifact-tool unavailable: native slide integration not exercised")
    def test_slides_export_is_hash_bound_native_and_reusable(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "assets").mkdir()
            Image.new("RGB", (16, 16), (20, 30, 40)).save(root / "assets" / "source.png")
            layouts = ["title", "narrative", "comparison", "chart", "image", "closing"]
            deck = {"identity": {"font": "Arial"}, "slides": [{"layout": layout, "title": f"Synthetic {layout}", "body": "Synthetic adapter proof", "sourceRefs": ["Synthetic source"], "rows": [["Before", "After"]], "categories": ["A", "B"], "series": [{"name": "Synthetic", "values": [1, 2]}], "imagePath": "assets/source.png"} for layout in layouts]}
            (root / "deck.json").write_text(json.dumps(deck))
            outputs = ["slides/deck.pptx", "slides/deck.pptx.inspect.ndjson", "slides/receipt.json", *[f"slides/slide-{index}.png" for index in range(1, 7)]]
            run = Runtime(root, "r1"); register_adapter_actions(run, {"node_path": str(NODE), "node_modules_root": str(NODE_MODULES)})
            run.init(INTENT, [stage("slides-export", ["deck.json", "assets/source.png"], outputs, ["slides-ooxml", "slides-receipt"])])
            first = run.execute("slides-export", "slides-export", {"spec": "deck.json"})
            self.assertEqual(first["status"], "passed")
            self.assertEqual(set(first["result"]["outputs"]), set(outputs))
            self.assertEqual(run.status()["stages"][0]["status"], "passed")
            self.assertEqual(run.execute("slides-export", "slides-export", {"spec": "deck.json"})["id"], first["id"])
            Image.new("RGB", (16, 16), (90, 30, 40)).save(root / "assets" / "source.png")
            self.assertEqual(run.status()["stages"][0]["status"], "stale")

    @unittest.skipUnless(NODE.is_file() and (NODE_MODULES / "playwright").is_dir(), "Node/Playwright unavailable")
    def test_web_runtime_receipt_is_real_and_reusable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<style>body{margin:0}.wide{width:900px}</style><button id=state onclick=\"document.body.dataset.state='opened'\">open</button><main class=wide>fixture</main>")
            (root / "style.css").write_text("main{padding:2px}")
            (root / "web.json").write_text(json.dumps({"entry": "index.html", "dependencies": ["style.css"], "viewports": [["390", 390, 900]], "themes": ["light"], "reduced_motion": "no-preference", "states": [{"name": "opened", "actions": [{"type": "click", "selector": "#state"}]}]}))
            outputs = ["proof/adapter-manifest.json", "proof/inspection.json", "proof/renders/manifest.json", "proof/renders/render-opened-390-light.png"]
            run = Runtime(root, "r1"); register_adapter_actions(run, {"node_path": str(NODE), "node_modules_root": str(NODE_MODULES)})
            run.init(INTENT, [stage("web-proof", ["index.html", "style.css", "web.json"], outputs, ["web-proof-artifacts"])])
            first = run.execute("web-proof", "web-proof", {"spec": "web.json"})
            self.assertEqual(first["status"], "passed")
            self.assertEqual(set(first["result"]["outputs"]), set(outputs))
            self.assertEqual(run.status()["stages"][0]["status"], "passed")
            manifest = json.loads((root / "proof/adapter-manifest.json").read_text())
            self.assertEqual(manifest["themes"], ["light"])
            self.assertEqual(manifest["reduced_motion"], "no-preference")
            self.assertEqual(manifest["states"], [{"name": "opened", "actions": [{"type": "click", "selector": "#state"}]}])
            second = run.execute("web-proof", "web-proof", {"spec": "web.json"})
            self.assertEqual(second["id"], first["id"])


if __name__ == "__main__":
    unittest.main()
