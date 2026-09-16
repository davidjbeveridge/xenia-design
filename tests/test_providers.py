import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills/xenia-media-router/scripts/provider_tool.py'


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = dict(os.environ, XDG_CONFIG_HOME=str(self.root / 'config'))

    def call(self, *args):
        result = subprocess.run([sys.executable, str(SCRIPT), *args, '--json'],
                                cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_project_override_drops_user_metadata(self):
        self.call('set', 'image', 'old', '--status', 'unavailable', '--reason', 'not installed')
        self.call('set', 'image', 'new', '--scope', 'project')
        result = self.call('resolve')
        self.assertEqual(result['providers']['image'], 'new')
        self.assertNotIn('image', result['provider_meta'])
        self.assertEqual(result['decisions']['image']['state'], 'requires-verification')

    def test_unresolved_blocks_until_explicit_status_change(self):
        self.call('set', 'music', 'gflow-cli', '--status', 'unresolved', '--reason', 'no music interface')
        self.assertEqual(self.call('resolve')['decisions']['music']['state'], 'blocked')
        self.call('set', 'music', 'gflow-cli')
        self.assertEqual(self.call('resolve')['decisions']['music']['state'], 'blocked')
        self.call('set', 'music', 'gflow-cli', '--status', 'preferred')
        result = self.call('resolve')
        self.assertEqual(result['decisions']['music']['state'], 'requires-verification')
        self.assertNotIn('reason', result['provider_meta']['music'])

    def test_new_provider_clears_stale_status_and_preserves_other_medium(self):
        self.call('set', 'image', 'builtin', '--alternative', 'other')
        self.call('set', 'music', 'old', '--status', 'unavailable')
        self.call('set', 'music', 'browser-music')
        result = self.call('resolve')
        self.assertEqual(result['providers']['image'], 'builtin')
        self.assertEqual(result['provider_meta']['image']['alternatives'], ['other'])
        self.assertNotIn('music', result['provider_meta'])

    def test_project_blocked_status_wins(self):
        self.call('set', 'video', 'user-provider')
        self.call('set', 'video', 'project-provider', '--scope', 'project', '--status', 'unresolved')
        result = self.call('resolve')
        self.assertEqual(result['decisions']['video'], {'provider': 'project-provider', 'state': 'blocked'})

    def test_preferences_never_authorize_spend(self):
        self.call('set', 'video', 'subscribed-service')
        contract = self.root / '.visual-design'
        contract.mkdir()
        (contract / 'project.json').write_text(json.dumps({'project': {'gates': {'spend': {'status': 'unapproved'}}}}))
        authorization = self.call('resolve')['authorization']
        self.assertFalse(authorization['generation_authorized'])
        self.assertEqual(Path(authorization['constraint_sources']['project']).resolve(), (contract / 'project.json').resolve())

    def test_legacy_user_preferences_are_read_without_rewrite(self):
        legacy = self.root / 'config' / 'visual-design-skills' / 'providers.json'
        legacy.parent.mkdir(parents=True)
        original = '{"providers": {"image": "legacy-image"}, "legacy": true}\n'
        legacy.write_text(original, encoding='utf-8')
        result = self.call('resolve')
        self.assertEqual(result['providers']['image'], 'legacy-image')
        self.assertEqual(Path(result['sources']['user']).resolve(), legacy.resolve())
        self.assertEqual(legacy.read_text(encoding='utf-8'), original)
        self.assertFalse((self.root / 'config' / 'xenia-design' / 'providers.json').exists())

    def test_malformed_legacy_preferences_fail_closed_without_replacement(self):
        legacy = self.root / 'config' / 'visual-design-skills' / 'providers.json'
        legacy.parent.mkdir(parents=True)
        original = '{malformed legacy file}\n'
        legacy.write_text(original, encoding='utf-8')
        result = subprocess.run(
            [sys.executable, str(SCRIPT), 'resolve', '--json'],
            cwd=self.root, env=self.env, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(legacy.read_text(encoding='utf-8'), original)

    def test_first_canonical_write_preserves_legacy_record_without_rewriting_it(self):
        legacy = self.root / 'config' / 'visual-design-skills' / 'providers.json'
        legacy.parent.mkdir(parents=True)
        original_data = {
            'providers': {'image': 'legacy-image', 'music': 'legacy-music'},
            'provider_meta': {'image': {'status': 'preferred'}},
            'unrelated': {'keep': True},
        }
        legacy.write_text(json.dumps(original_data, indent=2) + '\n', encoding='utf-8')
        result = self.call('set', 'video', 'new-video')
        canonical = self.root / 'config' / 'xenia-design' / 'providers.json'
        self.assertEqual(result['path'], str(canonical))
        self.assertEqual(legacy.read_text(encoding='utf-8'), json.dumps(original_data, indent=2) + '\n')
        saved = json.loads(canonical.read_text(encoding='utf-8'))
        self.assertEqual(saved['providers'], {'image': 'legacy-image', 'music': 'legacy-music', 'video': 'new-video'})
        self.assertEqual(saved['provider_meta'], original_data['provider_meta'])
        self.assertEqual(saved['unrelated'], original_data['unrelated'])
        resolved = self.call('resolve')
        self.assertEqual(resolved['providers'], saved['providers'])

    def test_malformed_legacy_preferences_refuse_first_canonical_write(self):
        legacy = self.root / 'config' / 'visual-design-skills' / 'providers.json'
        legacy.parent.mkdir(parents=True)
        original = '{malformed legacy file}\n'
        legacy.write_text(original, encoding='utf-8')
        result = subprocess.run(
            [sys.executable, str(SCRIPT), 'set', 'video', 'new-video', '--json'],
            cwd=self.root, env=self.env, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(legacy.read_text(encoding='utf-8'), original)
        self.assertFalse((self.root / 'config' / 'xenia-design' / 'providers.json').exists())


if __name__ == '__main__':
    unittest.main()
