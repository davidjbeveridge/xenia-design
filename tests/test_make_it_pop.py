"""Packaging and instruction contracts; not an evaluation of generated designs."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAME = "xenia-make-it-pop"
SKILL = ROOT / "skills" / NAME


def load_installer():
    spec = importlib.util.spec_from_file_location("make_it_pop_installer", ROOT / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MakeItPopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        cls.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        cls.installer = load_installer()

    def test_registered_once_and_in_alias_installation_closure(self):
        self.assertEqual(self.manifest["skills"].count(NAME), 1)
        self.assertIn(NAME, self.manifest["dependencies"]["xenia-design-director"])
        closure = self.installer.expand_dependencies(["xenia"], self.manifest)
        self.assertIn(NAME, closure)
        self.assertEqual(len(closure), len(set(closure)))

    def test_direct_installation_includes_referenced_specialists(self):
        referenced = set(re.findall(r"`(xenia-[a-z-]+)`", self.text))
        closure = set(self.installer.expand_dependencies([NAME], self.manifest))
        self.assertLessEqual(referenced, closure)
        self.assertNotIn("xenia-design-director", closure)

    def test_new_dependency_branch_does_not_create_a_cycle(self):
        dependencies = self.manifest["dependencies"]

        def visit(name, active):
            self.assertNotIn(name, active, f"Dependency cycle through {name}")
            self.assertIn(name, self.manifest["skills"])
            for child in dependencies.get(name, []):
                visit(child, active | {name})

        visit(NAME, set())

    def test_copied_skill_is_self_contained_and_links_resolve(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / NAME
            result = self.installer.install_one(SKILL, destination, link=False, force=False, dry_run=False)
            self.assertTrue(result.startswith("COPY"))
            for source in SKILL.rglob("*"):
                if source.is_file() and "__pycache__" not in source.parts:
                    self.assertEqual(source.read_bytes(), (destination / source.relative_to(SKILL)).read_bytes())
            for path in destination.rglob("*.md"):
                for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                    self.assertTrue((path.parent / target.split("#", 1)[0]).is_file(), target)

    def test_agent_metadata_and_leaf_invocation_policy(self):
        self.assertTrue(self.text.startswith(f"---\nname: {NAME}\n"))
        description = next(line for line in self.text.splitlines() if line.startswith("description: "))
        self.assertLessEqual(len(description.removeprefix("description: ")), 1024)
        self.assertLessEqual(len(self.text.splitlines()), 500)
        agent = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn('display_name: "Make It Pop"', agent)
        self.assertIn(f"${NAME}", agent)
        expected = str(self.manifest["implicit_invocation"].get(NAME, False)).lower()
        self.assertIn(f"allow_implicit_invocation: {expected}", agent)
        self.assertFalse(self.manifest["implicit_invocation"]["leaf_skills"])

    def test_discovery_and_director_routing_are_wired(self):
        for relative in (
            "skills/xenia/SKILL.md",
            "skills/xenia-design-director/SKILL.md",
            "skills/xenia-design-director/references/routing.md",
        ):
            with self.subTest(path=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn(NAME, text)
                self.assertIn('"make it pop"', text.lower())

    def test_core_decisions_are_not_hidden_in_optional_references(self):
        for contract in (
            "**Reimagine**", "**Recompose**", "**Amplify**",
            "scope and intensity independent", "attention hierarchy",
            "what must survive", "unprimed direction", "Do not simulate randomness",
            '"safe / medium / crazy"', "Critique-only never implements",
            "do not implement an unselected direction", "reduced-motion",
            "matching dimensions", "Invalidate stale evidence", 'On "more pop" again',
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.text)

    def test_evaluation_scenarios_cover_boundaries_and_are_not_claimed_as_proof(self):
        text = (SKILL / "references/acceptance.md").read_text(encoding="utf-8")
        for heading in (
            "Whole-artifact weak foundation", "Worthwhile idea, failing hierarchy",
            "Strong existing Xenia design", "Focused element", "Strict identity",
            "Static-only print", "Intentional excess", "Repeated-use tool",
            "Temporal or audiovisual work", "Repeated feedback",
            "Modest qualifier and collaborative review", "Missing or partial artifact",
            "Critique-only and non-triggers",
        ):
            with self.subTest(scenario=heading):
                self.assertIn(f"## {heading}\n", text)
        self.assertIn("not completed tests of agent judgment", text)
        self.assertIn("passing structural tests", text)

    def test_readme_documents_invocation_and_current_skill_count(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"${NAME}", text)
        self.assertIn(f"{len(self.manifest['skills']) - 1} namespaced skills", text)

    def test_shipped_skill_files_and_test_have_release_checksums(self):
        sums = {}
        for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            digest, name = line.split("  ", 1)
            self.assertNotIn(name, sums)
            sums[name] = digest
        paths = [p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        paths.append(Path(__file__))
        for path in paths:
            name = path.relative_to(ROOT).as_posix()
            with self.subTest(path=name):
                self.assertEqual(sums.get(name), hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
