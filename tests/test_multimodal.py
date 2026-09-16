import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/xenia-multimodal-system/scripts'


class MultimodalTests(unittest.TestCase):
    def run_tool(self, name, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True)

    def bootstrap(self, project, *args):
        return self.run_tool('bootstrap_project_system.py', project, '--system-name', 'Test system', '--brand-name', 'Test', '--routes', 'documents,slides', *args)

    def test_scoped_bootstrap_and_release_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            result = self.bootstrap(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            routes = project / '.visual-design-system/agent-harness/playbooks'
            self.assertEqual({p.stem for p in routes.glob('*.md')}, {'documents', 'slides'})
            checked = self.run_tool('validate_project_system.py', project)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            release = self.run_tool('validate_project_system.py', project, '--release')
            self.assertNotEqual(release.returncode, 0)

    def test_adoption_preserves_customization_and_agent_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            agent = project / 'AGENTS.md'
            agent.write_text('User instructions\n')
            self.assertEqual(self.bootstrap(project).returncode, 0)
            entrypoint = project / 'VISUAL_DESIGN_SYSTEM.md'
            custom = entrypoint.read_text() + '\nCanonical user customization\n'
            entrypoint.write_text(custom)
            self.assertNotEqual(self.bootstrap(project).returncode, 0)
            self.assertEqual(self.bootstrap(project, '--update').returncode, 0)
            self.assertEqual(entrypoint.read_text(), custom)
            self.assertEqual(agent.read_text(), 'User instructions\n')

    def test_external_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            project = Path(tmp)
            (project / '.visual-design-system').symlink_to(outside, target_is_directory=True)
            self.assertNotEqual(self.bootstrap(project, '--update').returncode, 0)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_existing_unwired_brand_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / 'BRAND.md').write_text('Existing canonical brand')
            result = self.bootstrap(project, '--entrypoint', 'BRAND.md', '--update')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((project / '.visual-design-system').exists())
            self.assertEqual((project / 'BRAND.md').read_text(), 'Existing canonical brand')

    def test_custom_entrypoint_and_route_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self.assertEqual(self.bootstrap(project, '--entrypoint', 'BRAND.md').returncode, 0)
            self.assertTrue((project / 'BRAND.md').is_file())
            self.assertFalse((project / 'VISUAL_DESIGN_SYSTEM.md').exists())
            result = self.run_tool('validate_project_system.py', project, '--entrypoint', 'BRAND.md')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotEqual(self.bootstrap(project, '--system-dir', '../escape').returncode, 0)
