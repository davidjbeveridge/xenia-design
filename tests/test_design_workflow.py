from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

W = load('workflow31', 'skills/xenia-discovery/scripts/discovery_tool.py')
D = load('directions31', 'skills/xenia-direction-explorer/scripts/direction_matrix.py')

class WorkflowTests(unittest.TestCase):
    def complete(self, root, stage='production', media=None):
        root = Path(root)
        (root / 'source.txt').write_text('source')
        (root / 'proof.txt').write_text('proof')
        def ref(path):
            return {'path': path, 'sha256': hashlib.sha256((root / path).read_bytes()).hexdigest()}
        w = W.initial('autopilot', media or ['web'], stage)
        w['stage'] = 'deliver'
        w['selection'] = {'id': 'selected', 'status': 'delegated', 'source': 'explicit user delegation', 'protected': []}
        w['artifact_sources'] = [ref('source.txt')]
        w['evidence'] = [dict(id='proof', inspection='inspected', kind='render', source_hashes={'source.txt': ref('source.txt')['sha256']}, **ref('proof.txt'))]
        w['checks'] = {name: {'status': 'passed', 'evidence': ['proof']} for name in W.BASE_CHECKS | {'functional', 'performance'}}
        w['quality'].update(score=9.2, dimensions={'craft': 9.2, 'clarity': 9.1}, isolation='independent')
        return w

    def test_initial_workflow_is_valid_but_not_finished(self):
        w = W.initial()
        self.assertEqual(W.validate_workflow(w)['errors'], [])
        self.assertTrue(W.validate_workflow(w, True)['errors'])

    def test_studio_requires_selection_before_implementation(self):
        record = {'workflow': W.initial('studio')}
        with self.assertRaises(ValueError): W.advance(record, 'design')
        record['workflow']['selection'].update(id='a', status='confirmed', source='user')
        self.assertEqual(W.advance(record, 'design')['workflow']['stage'], 'design')
        self.assertEqual(record['workflow']['stage'], 'discover')

    def test_autopilot_has_no_spurious_selection_pause(self):
        self.assertEqual(W.advance({'workflow': W.initial()}, 'design')['workflow']['stage'], 'design')

    def test_component_fix_does_not_require_brand_selection(self):
        record = {'workflow': W.initial('studio', ['component'], scope='focused-fix')}
        self.assertEqual(W.advance(record, 'design')['workflow']['stage'], 'design')

    def test_production_accepts_bound_inspected_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(W.validate_workflow(self.complete(temp), True, temp)['errors'], [])

    def test_concept_placeholder_is_honest_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp, 'concept')
            w['assets'] = [{'id': 'demo', 'medium': 'video', 'status': 'placeholder', 'required': True, 'purpose': 'demonstration', 'meaning': 'workflow example', 'rights': 'unknown', 'label': 'Footage to be supplied', 'replacement_brief': '20-second product demonstration, captioned, 16:9', 'evidence': ['proof']}]
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])
            w['delivery_stage'] = 'production'
            self.assertTrue(any('unfinished' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_placeholder_without_label_is_rejected(self):
        w = W.initial(delivery_stage='concept')
        w['assets'] = [{'id': 'demo', 'medium': 'video', 'status': 'placeholder', 'required': True, 'purpose': 'example', 'meaning': 'process', 'rights': 'unknown'}]
        self.assertTrue(any('label' in e for e in W.validate_workflow(w)['errors']))

    def test_stale_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            (Path(temp) / 'source.txt').write_text('changed')
            self.assertTrue(any('stale' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_uninspected_evidence_is_not_proof(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['evidence'][0]['inspection'] = 'uninspected'
            self.assertTrue(W.validate_workflow(w, True, temp)['errors'])

    def test_high_average_does_not_hide_regression(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp)
            w['quality']['protected'] = [{'name': 'warmth', 'status': 'regressed'}]
            self.assertTrue(any('regressed' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_nan_and_boolean_scores_are_rejected(self):
        for value in (float('nan'), float('inf'), True, '9.8'):
            with tempfile.TemporaryDirectory() as temp:
                w = self.complete(temp); w['quality']['score'] = value
                self.assertTrue(W.validate_workflow(w, True, temp)['errors'])

    def test_asset_feedback_preserves_selection_and_invalidates_proof(self):
        with tempfile.TemporaryDirectory() as temp:
            record = {'workflow': self.complete(temp)}
            result = W.feedback(record, 'Keep warmth, replace illustrations', 'asset', 'hero', 'user', 'Try photography')
            self.assertEqual(result['workflow']['stage'], 'design')
            self.assertEqual(result['workflow']['selection'], record['workflow']['selection'])
            self.assertEqual(result['workflow']['feedback'][0]['scope'], 'task')
            self.assertEqual(result['workflow']['feedback'][0]['text'], 'Keep warmth, replace illustrations')
            self.assertIsNone(result['workflow']['quality']['score'])
            self.assertTrue(result['workflow']['invalidated'])
            self.assertEqual(record['workflow']['quality']['score'], 9.2)

    def test_direction_feedback_reopens_discovery(self):
        result = W.feedback({'workflow': W.initial()}, 'Wrong audience', 'brief', 'audience', 'user')
        self.assertEqual(result['workflow']['stage'], 'discover')
        self.assertEqual(result['workflow']['selection']['status'], 'proposed')

    def test_video_and_audio_need_real_inspection(self):
        for medium, message in [('video', 'playback'), ('audio', 'listening')]:
            with tempfile.TemporaryDirectory() as temp:
                w = self.complete(temp, media=[medium])
                self.assertTrue(any(message in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_plateau_changes_strategy_not_acceptance(self):
        q = {'score': 8.4, 'cycles': [{'score': 8.3, 'gap': 'weak imagery'}, {'score': 8.4, 'gap': 'weak imagery'}]}
        self.assertEqual(W.next_review_action(q, {'max_cycles': 6, 'target_score': 9}), 'diagnose-and-change-approach')
        self.assertEqual(W.next_review_action(q, {'max_cycles': 2, 'target_score': 9}), 'unfinished-budget-exhausted')

    def test_invalid_file_paths_and_symlinks(self):
        self.assertIsNotNone(W.verify_file(None, {'path': '../escape', 'sha256': 'a' * 64}))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'real').write_text('x'); (root / 'alias').symlink_to(root / 'real')
            self.assertIn('symlink', W.verify_file(root, {'path': 'alias', 'sha256': hashlib.sha256(b'x').hexdigest()}))

    def test_duplicate_evidence_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp); w['evidence'].append(copy.deepcopy(w['evidence'][0]))
            self.assertTrue(any('duplicate' in e for e in W.validate_workflow(w, True, temp)['errors']))

    def test_media_validation(self):
        for media in (['web', 'web'], ['unsupported'], [[]]):
            with self.assertRaises(ValueError): W.initial(media=media)

    def test_seed_replay_and_distance(self):
        a = D.generate(6, 'same', [], [], pool_size=80)
        self.assertEqual(a, D.generate(6, 'same', [], [], pool_size=80))
        self.assertNotEqual(a['directions'], D.generate(6, 'other', [], [], pool_size=80)['directions'])
        for i, row in enumerate(a['directions']):
            for previous in a['directions'][:i]:
                self.assertGreaterEqual(D.distance(row, previous, a['distance_axes']), a['min_distance'])

    def test_contradictory_locks_and_exclusions_fail(self):
        key, values = next(iter(D.load_axes().items()))
        with self.assertRaises(ValueError): D.generate(2, 'x', [(key, values[0]), (key, values[1])], [])
        with self.assertRaises(ValueError): D.generate(2, 'x', [(key, values[0])], [(key, values[0])])

    def test_insufficient_diversity_is_not_silently_relaxed(self):
        locks = [(key, values[0]) for key, values in D.load_axes().items() if key in D.MEANINGFUL]
        with self.assertRaises(ValueError): D.generate(2, 'x', locks, [], min_distance=1)

    def test_runbook_modes_and_legacy_record(self):
        runbook = load('runbook31', 'skills/xenia-design-director/scripts/runbook.py')
        record = runbook.initialize('greenfield', 'example', 'Brief', mode='studio', media=['print'], delivery_stage='concept')
        self.assertEqual(record['workflow']['media'], ['print'])
        self.assertIn('xenia-discovery', record['route'])
        self.assertEqual(runbook.validate(record, False)['errors'], [])
        del record['workflow']
        self.assertEqual(runbook.validate(record, False)['errors'], [])

    def test_manifest_dependency_closure(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        seen = set()
        def visit(name):
            if name in seen: return
            seen.add(name)
            for child in manifest['dependencies'].get(name, []): visit(child)
        visit('xenia')
        for name in ('xenia-discovery', 'xenia-design-research', 'xenia-visual-metaphor', 'xenia-naming', 'xenia-iconography'):
            self.assertIn(name, seen)
            self.assertTrue((ROOT / 'skills' / name / 'agents/openai.yaml').is_file())

    def test_gate_enforces_workflow_and_labels_concept(self):
        gate = load('gate31', 'skills/xenia-production-gate/scripts/gate_tool.py')
        self.assertTrue(gate.workflow_issues(None, True, None)[0])
        with tempfile.TemporaryDirectory() as temp:
            w = self.complete(temp, 'concept')
            path = Path(temp) / 'run.json'; path.write_text(json.dumps({'workflow': w}))
            issues, stage = gate.workflow_issues(path, True, Path(temp))
            self.assertEqual(issues, []); self.assertEqual(stage, 'concept')

if __name__ == '__main__':
    unittest.main()
