import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))

from runtime.actions import register_runtime_actions
from runtime.engine import Runtime, file_hash
from runtime.web_authoring_action import web_author


INTENT = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard", "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web"], "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [], "representation_constraints": {}}
FILES = ["index.html", "styles.css", "scene.json", "entry.mjs", "scene-player.mjs", "receipt.json"]


def source_hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def web_spec(source: str = "brief.txt") -> dict:
    return {
        "schema_version": 1,
        "identity": {"name": "Field Notes", "colors": {"foreground": "#102030", "background": "#f4f1e8"}, "type": {"family": "system-ui", "size": 16}},
        "content": {"title": "A decision", "intro": "Compare signals safely", "synthetic_disclosure": "Synthetic explanatory material.", "claims": [{"id": "c1", "text": "The first signal is illustrative.", "source": "synthetic"}]},
        "scene": {"width": 640, "height": 400, "states": [{"id": "start", "objects": [{"id": "signal", "anchor": "signal", "x": 10, "y": 20, "scale": 1, "opacity": 1, "claim_ids": ["c1"]}]}, {"id": "focus", "objects": [{"id": "signal", "anchor": "signal", "x": 300, "y": 120, "scale": 1.2, "opacity": 1, "claim_ids": ["c1"]}]}], "transitions": [{"from": "start", "to": "focus"}]},
        "sources": [{"path": source, "sha256": source_hash(b"known source")}],
    }


def stage(output_dir: str = "site", *, inputs=None, outputs=None, checks=None) -> dict:
    return {"schema_version": 1, "id": "author", "deps": [], "inputs": inputs or ["scene.json", "brief.txt"], "execution_class": "deterministic", "budget": {"max_active_seconds": 30, "max_attempts": 2}, "outputs": outputs or [f"{output_dir}/{name}" for name in FILES], "checks": checks or ["web-authoring-sources"], "status": "ready"}


class WebAuthoringActionTests(unittest.TestCase):
    def prepare(self, root: Path, *, source="brief.txt", payload=None):
        (root / source).parent.mkdir(parents=True, exist_ok=True)
        (root / source).write_bytes(b"known source")
        value = payload or web_spec(source)
        (root / "scene.json").write_text(json.dumps(value), encoding="utf-8")
        return value

    def test_runtime_execute_verifies_hashes_reuses_and_preserves_stale_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.prepare(root)
            run = Runtime(root, "web-author")
            register_runtime_actions(run)
            current = stage()
            run.init(INTENT, [current])
            first = run.execute("author", "web-author", {"spec": "scene.json", "output_dir": "site"})
            self.assertEqual(first["status"], "passed")
            self.assertEqual(set(first["result"]["outputs"]), set(current["outputs"]))
            self.assertEqual(first["artifact_hashes"], {name: file_hash(root / name) for name in current["outputs"]})
            self.assertEqual(run.execute("author", "web-author", {"spec": "scene.json", "output_dir": "site"})["id"], first["id"])
            old_hash = file_hash(root / "site/index.html")
            changed = web_spec()
            changed["content"]["title"] = "Changed input"
            (root / "scene.json").write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(run.status()["stages"][0]["status"], "stale")
            with self.assertRaisesRegex(ValueError, "overwrite is forbidden|must be fresh"):
                run.execute("author", "web-author", {"spec": "scene.json", "output_dir": "site"})
            self.assertEqual(file_hash(root / "site/index.html"), old_hash)
            self.assertEqual(run.status()["stages"][0]["status"], "failed")

    def test_exact_declarations_and_malformed_inputs_fail_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.prepare(root)
            current = stage()
            for parameters, modified in (
                ({"spec": "scene.json"}, current),
                ({"spec": "scene.json", "output_dir": "site", "extra": True}, current),
                ({"spec": "scene.json", "output_dir": "site"}, stage(inputs=["scene.json"])),
                ({"spec": "scene.json", "output_dir": "site"}, stage(outputs=["site/index.html"])),
                ({"spec": "scene.json", "output_dir": "site"}, stage(checks=["file-exists"])),
            ):
                with self.subTest(parameters=parameters, stage=modified["inputs"]):
                    with self.assertRaises(ValueError):
                        web_author(root, parameters, modified)
                    self.assertFalse((root / "site").exists())
            malformed = copy.deepcopy(web_spec())
            malformed["sources"][0]["sha256"] = "not-a-hash"
            (root / "scene.json").write_text(json.dumps(malformed), encoding="utf-8")
            with self.assertRaises(ValueError):
                web_author(root, {"spec": "scene.json", "output_dir": "site"}, current)
            self.assertFalse((root / "site").exists())
            (root / "scene.json").write_text(json.dumps(web_spec()), encoding="utf-8")
            (root / "brief.txt").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                web_author(root, {"spec": "scene.json", "output_dir": "site"}, current)
            self.assertFalse((root / "site").exists())

    def test_reserved_input_alias_symlink_and_existing_output_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.prepare(root)
            with self.assertRaisesRegex(ValueError, "reserved"):
                web_author(root, {"spec": "scene.json", "output_dir": ".visual-design/site"}, stage(".visual-design/site"))
            with self.assertRaisesRegex(ValueError, "overlap"):
                web_author(root, {"spec": "scene.json", "output_dir": "scene.json"}, stage("scene.json"))
            (root / "linked").symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                web_author(root, {"spec": "scene.json", "output_dir": "linked/site"}, stage("linked/site"))
            (root / "site").mkdir()
            with self.assertRaisesRegex(ValueError, "new; overwrite is forbidden"):
                web_author(root, {"spec": "scene.json", "output_dir": "site"}, stage())

    def test_source_leaf_symlink_and_runtime_closure_are_guarded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "actual.txt").write_bytes(b"known source")
            (root / "brief.txt").symlink_to(root / "actual.txt")
            (root / "scene.json").write_text(json.dumps(web_spec()), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "regular declared file"):
                web_author(root, {"spec": "scene.json", "output_dir": "site"}, stage())
            run = Runtime(root, "closure")
            register_runtime_actions(run)
            names = {path.name for path in run.actions["web-author"].closure}
            self.assertEqual(names, {"web_authoring_action.py", "web_authoring.py", "scene.py", "scene-player.mjs"})


if __name__ == "__main__":
    unittest.main()
