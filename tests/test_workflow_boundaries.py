from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import test_design_workflow as workflow_fixtures
W, load, ROOT = workflow_fixtures.W, workflow_fixtures.load, workflow_fixtures.ROOT

class WorkflowBoundaryTests(unittest.TestCase):
    def complete(self, temp, **kwargs):
        return workflow_fixtures.WorkflowTests().complete(temp, **kwargs)

    def test_malformed_nested_values_return_errors(self):
        for key, value in [('scope', []), ('schema_version', True), ('media', []), ('evidence', {}), ('selection', []), ('quality', []), ('budget', None)]:
            w = W.initial(); w[key] = value
            self.assertTrue(W.validate_workflow(w, True)['errors'], key)
        for key in ('cycles', 'protected', 'severe_gaps'):
            w = W.initial(); w['quality'][key] = 'bad'
            self.assertTrue(W.validate_workflow(w, True)['errors'])

    def test_empty_explicit_media_does_not_silently_become_web(self):
        with self.assertRaises(ValueError): W.initial(media=[])

    def test_unselected_studio_concepts_can_be_presented(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp, stage='concept'); w['mode'] = 'studio'
            w['selection'] = {'id': None, 'status': 'open', 'source': None, 'protected': []}
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])
            w['delivery_stage'] = 'production'
            self.assertTrue(W.validate_workflow(w, True, temp)['errors'])

    def test_critique_only_can_finish_with_a_low_artifact_score(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp); w['scope'] = 'critique-only'
            w['quality'].update(score=4.0, severe_gaps=['Weak hierarchy'], dimensions={'craft': 4.0})
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_selected_strength_cannot_be_omitted_from_review(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp); w['selection']['protected'] = ['warmth']
            self.assertTrue(any('lacks an explicit review' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['quality']['protected'] = [{'name': 'warmth', 'status': 'preserved'}]
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_old_render_cannot_be_rebound_by_only_updating_source_registry(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            source = Path(temp) / 'source.txt'; source.write_text('changed')
            w['artifact_sources'][0]['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertTrue(any('not bound' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_video_inside_a_webpage_still_needs_playback(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['assets'] = [{'id': 'hero', 'medium': 'video', 'status': 'ready', 'required': True, 'purpose': 'demonstration', 'meaning': 'literal example', 'rights': 'cleared', 'evidence': ['proof']}]
            self.assertTrue(any('playback' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['evidence'][0]['kind'] = 'playback'
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_unknown_production_rights_are_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['assets'] = [{'id': 'photo', 'medium': 'image', 'status': 'ready', 'required': False, 'purpose': 'example', 'meaning': 'context', 'rights': 'unknown', 'evidence': ['proof']}]
            self.assertTrue(any('rights' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_gate_verifies_files_without_explicit_project_flag(self):
        gate = load('gate31boundaries', 'skills/xenia-production-gate/scripts/gate_tool.py')
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            path = Path(temp) / 'run.json'; path.write_text(json.dumps({'workflow': w}))
            (Path(temp) / 'proof.txt').unlink()
            issues, _ = gate.workflow_issues(path, True, None)
            self.assertTrue(any('missing' in i.message for i in issues))

    def test_feedback_cli_persists_valid_json_and_never_changes_original_on_error(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'run.json'; path.write_text(json.dumps({'workflow': self.complete(temp)}))
            tool = ROOT / 'skills/xenia-discovery/scripts/discovery_tool.py'
            result = subprocess.run([sys.executable, str(tool), 'feedback', str(path), '--text', 'Keep warmth', '--kind', 'asset', '--target', 'hero', '--source', 'user'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            parsed = json.loads(path.read_text())
            self.assertEqual(parsed['workflow']['feedback'][0]['text'], 'Keep warmth')
            before = path.read_bytes()
            result = subprocess.run([sys.executable, str(tool), 'advance', str(path), 'missing'], capture_output=True)
            self.assertNotEqual(result.returncode, 0); self.assertEqual(before, path.read_bytes())

    def test_mode_and_scope_route_keep_meaning_and_assets_before_implementation(self):
        runbook = load('runbook31boundaries', 'skills/xenia-design-director/scripts/runbook.py')
        r = runbook.initialize('greenfield', 'sample', 'sample')['route']
        self.assertLess(r.index('xenia-creative-seeds'), r.index('xenia-visual-metaphor'))
        self.assertLess(r.index('xenia-media-router'), r.index('xenia-image-enrichment'))
        self.assertLess(r.index('xenia-image-enrichment'), r.index('implementation'))
        self.assertLess(r.index('studio-review-or-delegated-selection'), r.index('implementation'))
