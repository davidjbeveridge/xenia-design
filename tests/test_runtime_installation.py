"""Fresh-install closure and manual rollback proof for the Xenia runtime.

Every target in these tests is a temporary project outside this checkout.  The
installer intentionally has no uninstall or rollback command; the last test
exercises the documented backup/move/restore procedure instead.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import hashlib


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install.py"
PYTHON = Path(os.environ.get("XENIA_TEST_PYTHON", sys.executable))
NODE = Path(os.environ.get("XENIA_NODE") or shutil.which("node") or "")
NODE_MODULES = Path(os.environ.get("XENIA_NODE_MODULES_ROOT", ROOT / "node_modules")).resolve()


def _run(*args: Path | str, cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.pop("NODE_PATH", None)
    environment.pop("XENIA_NODE_MODULES_ROOT", None)
    result = subprocess.run(
        [str(arg) for arg in args], cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env=environment, check=False,
    )
    if check and result.returncode:
        raise AssertionError(
            f"command failed ({result.returncode}): {' '.join(map(str, args))}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def _files(directory: Path) -> dict[Path, bytes]:
    return {
        path.relative_to(directory): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


class RuntimeInstallationTests(unittest.TestCase):
    selected = "xenia-design-director,xenia-web-proof"

    def _install(self, project: Path, *, force: bool = False) -> Path:
        command: list[Path | str] = [
            PYTHON, INSTALLER, "--target", "codex-repo", "--repo", project,
            "--skills", self.selected, "--no-dependencies",
        ]
        if force:
            command.append("--force")
        _run(*command, cwd=project)
        return project / ".agents" / "skills"

    def test_fresh_selective_copy_has_runtime_and_web_proof_closure(self) -> None:
        with tempfile.TemporaryDirectory(prefix="xenia-install-") as temporary:
            project = Path(temporary) / "consumer-project"
            elsewhere = Path(temporary) / "elsewhere"
            project.mkdir()
            elsewhere.mkdir()
            installed = self._install(project)
            director = installed / "xenia-design-director"
            web_proof = installed / "xenia-web-proof"

            self.assertEqual(_files(ROOT / "skills" / "xenia-design-director"), _files(director))
            self.assertEqual(_files(ROOT / "skills" / "xenia-web-proof"), _files(web_proof))
            self.assertTrue((director / "runtime" / "assets" / "workbench.html").is_file())
            self.assertTrue((director / "runtime" / "adapters" / "slides.mjs").is_file())
            self.assertTrue((web_proof / "scripts" / "capture.mjs").is_file())

            # The installed CLI establishes its own runtime import root; it must
            # not reach back into this source checkout through PYTHONPATH or cwd.
            imported = _run(
                PYTHON, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import runtime; print(runtime.__file__)",
                director, cwd=elsewhere,
            )
            self.assertIn(str(director), imported.stdout)
            self.assertNotIn(str(ROOT), imported.stdout)

            doctor = _run(
                PYTHON, director / "scripts" / "xenia.py", "--project", project,
                "--json", "doctor", cwd=elsewhere,
            )
            report = json.loads(doctor.stdout)
            self.assertTrue(report["ok"])
            self.assertIn("actions", report)

    @unittest.skipUnless(NODE.is_file() and (NODE_MODULES / "playwright" / "package.json").is_file() and (NODE_MODULES / "@oai" / "artifact-tool" / "package.json").is_file(), "configured Node package root unavailable")
    def test_fresh_install_runs_web_and_slides_only_with_explicit_module_root(self) -> None:
        with tempfile.TemporaryDirectory(prefix="xenia-install-node-") as temporary:
            project = Path(temporary) / "consumer-project"; elsewhere = Path(temporary) / "elsewhere"
            project.mkdir(); elsewhere.mkdir(); installed = self._install(project); director = installed / "xenia-design-director"
            self.assertFalse((installed / "node_modules").exists())
            (project / "index.html").write_text("<!doctype html><button id=state onclick=\"document.body.dataset.state='opened'\">open</button><main>portable fixture</main>", encoding="utf-8")
            (project / "style.css").write_text("main{padding:2px}", encoding="utf-8")
            (project / "assets").mkdir()
            from PIL import Image
            Image.new("RGB", (16, 16), (20, 30, 40)).save(project / "assets" / "source.png")
            layouts = ["title", "narrative", "comparison", "chart", "image", "closing"]
            deck = {"identity": {"font": "Arial"}, "slides": [{"layout": layout, "title": f"Portable {layout}", "body": "Synthetic installation proof", "sourceRefs": ["Synthetic source"], "rows": [["Before", "After"]], "categories": ["A", "B"], "series": [{"name": "Synthetic", "values": [1, 2]}], "imagePath": "assets/source.png"} for layout in layouts]}
            (project / "deck.json").write_text(json.dumps(deck), encoding="utf-8")
            web_spec = {"entry": "index.html", "dependencies": ["style.css"], "viewports": [["390", 390, 900]], "themes": ["light"], "reduced_motion": "reduce", "states": [{"name": "opened", "actions": [{"type": "click", "selector": "#state"}]}]}
            (project / "web.json").write_text(json.dumps(web_spec), encoding="utf-8")
            intent = {"schema_version": 1, "audience": "users", "outcome": "artifact", "ambition": "standard", "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web", "slides"], "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [], "representation_constraints": {}}
            web_outputs = ["proof/adapter-manifest.json", "proof/inspection.json", "proof/renders/manifest.json", "proof/renders/render-opened-390-light.png"]
            slide_outputs = ["slides/deck.pptx", "slides/deck.pptx.inspect.ndjson", "slides/receipt.json", *[f"slides/slide-{index}.png" for index in range(1, 7)]]
            stage = lambda identifier, inputs, outputs, checks: {"schema_version": 1, "id": identifier, "deps": [], "inputs": inputs, "execution_class": "deterministic", "budget": {"max_active_seconds": 60, "max_attempts": 1}, "outputs": outputs, "checks": checks, "status": "ready"}
            (project / "run.json").write_text(json.dumps({"intent": intent, "stages": [stage("web", ["index.html", "style.css", "web.json"], web_outputs, ["web-proof-artifacts"]), stage("slides", ["deck.json", "assets/source.png"], slide_outputs, ["slides-ooxml", "slides-receipt"])]}), encoding="utf-8")
            config = project / "adapters.json"; config.write_text(json.dumps({"node_path": str(NODE.resolve()), "node_modules_root": str(NODE_MODULES)}), encoding="utf-8")
            source_hashes = {name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in ("index.html", "style.css", "deck.json", "assets/source.png")}
            cli = [PYTHON, director / "scripts" / "xenia.py", "--project", project, "--adapter-config", config, "--json"]
            _run(*cli, "init", project / "run.json", cwd=elsewhere)
            web = json.loads(_run(*cli, "execute", "web", "web-proof", json.dumps({"spec": "web.json"}), cwd=elsewhere).stdout)
            slides = json.loads(_run(*cli, "execute", "slides", "slides-export", json.dumps({"spec": "deck.json"}), cwd=elsewhere).stdout)
            self.assertEqual(set(web["result"]["outputs"]), set(web_outputs))
            self.assertEqual(set(slides["result"]["outputs"]), set(slide_outputs))
            self.assertEqual(source_hashes, {name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in source_hashes})
            self.assertTrue(all((project / name).is_file() for name in web_outputs + slide_outputs))
            doctor = json.loads(_run(*cli, "doctor", cwd=elsewhere).stdout)
            self.assertTrue(doctor["adapters"]["web"]["playwright"]["available"])
            self.assertTrue(doctor["adapters"]["slides"]["artifact_tool"]["available"])

    def test_upgrade_and_documented_manual_backup_restore_preserve_unrelated_state(self) -> None:
        with tempfile.TemporaryDirectory(prefix="xenia-install-") as temporary:
            project = Path(temporary) / "consumer-project"
            project.mkdir()
            installed = self._install(project)
            unrelated_skill = installed / "imagegen" / "keep.txt"
            unrelated_skill.parent.mkdir(parents=True)
            unrelated_skill.write_text("unrelated", encoding="utf-8")
            unrelated_project_file = project / "VISUAL_DESIGN_SYSTEM.md"
            unrelated_project_file.write_text("custom identity", encoding="utf-8")

            self._install(project, force=True)
            self.assertEqual(unrelated_skill.read_text(encoding="utf-8"), "unrelated")
            self.assertEqual(unrelated_project_file.read_text(encoding="utf-8"), "custom identity")

            # INSTALL.md documents this manual procedure because install.py has
            # no uninstall/rollback command: move selected skill directories to
            # a backup outside discovery, then copy them back to restore.
            backup = project / "xenia-manual-backup"
            backup.mkdir()
            selected_names = ("xenia-design-director", "xenia-web-proof")
            for name in selected_names:
                shutil.move(str(installed / name), backup / name)
            self.assertTrue(unrelated_skill.is_file())
            self.assertFalse((installed / "xenia-design-director").exists())
            for name in selected_names:
                shutil.copytree(backup / name, installed / name)
            self.assertTrue((installed / "xenia-design-director" / "runtime" / "engine.py").is_file())
            self.assertTrue((installed / "xenia-web-proof" / "scripts" / "inspect.mjs").is_file())
            self.assertEqual(unrelated_skill.read_text(encoding="utf-8"), "unrelated")
            self.assertEqual(unrelated_project_file.read_text(encoding="utf-8"), "custom identity")


if __name__ == "__main__":
    unittest.main()
