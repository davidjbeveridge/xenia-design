"""Executable preservation regressions. Synthetic fixtures are not client-site audits."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'skills/xenia-production-gate/scripts/preservation.py'
spec = importlib.util.spec_from_file_location('xenia_preservation_test', HELPER)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def plan():
    contexts = [{'id': 'desktop', 'route': '/', 'viewport': {'width': 800, 'height': 600},
                 'reduced_motion': 'no-preference', 'color_scheme': 'light'}]
    probes = {
        'identity_assets': {'kind': 'asset', 'selector': '#logo'},
        'palette': {'kind': 'color', 'selector': 'body', 'property': 'background-color'},
        'critical_content': {'kind': 'text', 'selector': 'h1', 'contains': 'Real service'},
        'functional_paths': {'kind': 'link', 'selector': '#contact'},
        'interactions': {'kind': 'behavior', 'selector': '#result', 'actions': [{'type': 'click', 'selector': '#toggle'}], 'expect': {'kind': 'text', 'value': 'Open'}},
        'motion': {'kind': 'motion', 'selector': '#scene', 'sample_ms': 100, 'min_changed_fraction': 0.01},
        'domain_realism': {'kind': 'review', 'selector': '#scene'},
    }
    return {'schema_version': 1, 'contexts': contexts,
            'coverage': {cat: {'status': 'reviewed', 'notes': 'Synthetic fixture inventory reviewed.'} for cat in p.CATEGORIES},
            'items': [{'id': cat, 'category': cat, 'label': cat, 'rationale': 'Protect the original observed requirement.', 'contexts': ['desktop'], 'probe': probe} for cat, probe in probes.items()]}


class PreservationTests(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'source.html').write_text('original source', encoding='utf-8')
        (self.root / 'source.snapshot').write_bytes((self.root / 'source.html').read_bytes())
        Image.new('RGB', (20, 20), 'black').save(self.root / 'render.png')
        for i, color in enumerate(('black', 'white', 'black')):
            Image.new('RGB', (20, 20), color).save(self.root / f'frame-{i}.png')
        self.plan = plan()
        self.save('plan.json', self.plan)
        self.plan_ref = self.ref('plan.json')
        self.before = self.observation('baseline')
        self.after = self.observation('candidate')
        self.save('before.json', self.before)
        self.save('after.json', self.after)
        self.record = {'workflow': {'revision_skill': 'xenia-make-it-pop', 'preservation': {
            'plan': self.plan_ref, 'baseline': self.ref('before.json'), 'candidate': self.ref('after.json'), 'review': None}}}
        self.refresh_review()

    def save(self, name, value):
        (self.root / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

    def ref(self, name):
        return p.reference(self.root, name)

    def observation(self, phase):
        evidence = {'render': {'kind': 'render', 'file': self.ref('render.png')}}
        evidence.update({f'f{i}': {'kind': 'frame', 'file': self.ref(f'frame-{i}.png')} for i in range(3)})
        values = {
            'identity_assets': {'loaded': True, 'sha256': 'a' * 64},
            'palette': {'color': 'rgb(20, 30, 40)'},
            'critical_content': {'text': 'Real service, real people'},
            'functional_paths': {'destination': '/contact'},
            'interactions': {'exercised': True, 'passed': True},
            'motion': {'frames': ['f0', 'f1', 'f2']},
            'domain_realism': {'review': 'unverified'},
        }
        return {'schema_version': 1, 'kind': 'xenia-preservation-observation', 'phase': phase,
                'plan_sha256': self.plan_ref['sha256'], 'contexts': copy.deepcopy(self.plan['contexts']),
                'sources': {'source.html': self.ref('source.html')['sha256']},
                'source_archives': {'source.html': self.ref('source.snapshot')}, 'evidence': evidence,
                'items': [{'id': k, 'context': 'desktop', 'present': True, 'value': v, 'evidence': ['render']} for k, v in values.items()]}

    def refresh_review(self):
        binding = self.record['workflow']['preservation']
        self.review = {key: binding[key] for key in ('plan', 'baseline', 'candidate')}
        self.review['items'] = [{'id': cat, 'context': 'desktop', 'status': 'preserved', 'reviewer': 'synthetic test inspector', 'finding': 'Synthetic before/after fixture inspected; requirement preserved.'} for cat in p.CATEGORIES]
        self.save('review.json', self.review)
        binding['review'] = self.ref('review.json')

    def updated_after(self, refresh_review=True):
        self.save('after.json', self.after)
        self.record['workflow']['preservation']['candidate'] = self.ref('after.json')
        if refresh_review:
            self.refresh_review()

    def result(self):
        return p.verify_run(self.record, self.root)

    def row(self, cat):
        return next(r for r in self.after['items'] if r['id'] == cat)

    def assert_fails(self, message):
        result = self.result()
        self.assertEqual(result['status'], 'FAIL', result)
        self.assertIn(message, ' '.join(result['errors']))

    def test_complete_preservation_passes(self):
        self.assertEqual(self.result()['status'], 'PASS')
        self.assertEqual(self.result()['checked'], 7)

    def test_each_disappeared_category_fails_even_with_positive_reviews(self):
        original = copy.deepcopy(self.after)
        for cat in p.CATEGORIES:
            with self.subTest(category=cat):
                self.after = copy.deepcopy(original)
                self.row(cat)['present'] = False
                self.updated_after()
                self.assert_fails(cat)

    def test_omitted_items_and_contexts_do_not_pass_by_intersection(self):
        self.after['items'].pop()
        self.updated_after()
        self.assert_fails('disappeared')

    def test_replaced_logo_same_filename_is_detected(self):
        self.row('identity_assets')['value']['sha256'] = 'b' * 64
        self.updated_after()
        self.assert_fails('protected sha256 changed')

    def test_palette_drift_is_detected(self):
        self.row('palette')['value']['color'] = 'rgb(250, 240, 0)'
        self.updated_after()
        self.assert_fails('protected color changed')

    def test_critical_text_and_repointed_cta_fail(self):
        self.row('critical_content')['value']['text'] = 'Something completely different'
        self.row('functional_paths')['value']['destination'] = '/not-contact'
        self.updated_after()
        self.assert_fails('critical text disappeared')
        self.assert_fails('protected destination changed')

    def test_dead_interaction_is_not_a_preserved_control(self):
        self.row('interactions')['value'] = {'exercised': True, 'passed': False}
        self.updated_after()
        self.assert_fails('interaction outcome')

    def test_restoring_brand_does_not_hide_lost_motion(self):
        self.row('motion')['value']['frames'] = ['f0', 'f0', 'f0']
        self.updated_after()
        self.assert_fails('motion stopped')

    def test_screenshot_alone_is_not_motion_proof(self):
        self.row('motion')['value']['frames'] = ['render', 'render', 'render']
        self.updated_after()
        self.assert_fails('frame evidence')

    def test_realism_and_whole_composition_are_not_auto_approved(self):
        self.record['workflow']['preservation']['review'] = None
        self.assert_fails('domain_realism')
        self.assert_fails('identity_assets')
        self.assert_fails('palette')

    def test_review_regression_cannot_be_hidden_by_machine_pass(self):
        self.review['items'][-1]['status'] = 'regressed'
        self.save('review.json', self.review)
        self.record['workflow']['preservation']['review'] = self.ref('review.json')
        self.assert_fails('regressed')

    def test_stale_review_after_new_capture_fails(self):
        self.after['capture_note'] = 'new source revision'
        self.updated_after(refresh_review=False)
        self.assert_fails('review is stale')

    def test_source_mutation_invalidates_candidate_but_archived_baseline_remains_valid(self):
        (self.root / 'source.html').write_text('edited after capture')
        self.assert_fails('candidate evidence is stale')

    def test_evidence_tampering_fails(self):
        (self.root / 'render.png').write_bytes(b'changed')
        self.assert_fails('changed evidence')

    def test_plan_cannot_be_relaxed_after_lock(self):
        self.plan['items'].pop()
        self.save('plan.json', self.plan)
        self.assert_fails('changed evidence')

    def test_matching_dimensions_and_motion_preferences_required(self):
        self.after['contexts'][0]['reduced_motion'] = 'reduce'
        self.updated_after()
        self.assert_fails('contexts differ')

    def test_empty_or_unreviewed_inventory_cannot_pass(self):
        for mutation in ('omit', 'empty', 'unreviewed'):
            with self.subTest(mutation=mutation):
                value = plan()
                if mutation == 'omit': del value['coverage']['motion']
                elif mutation == 'empty': value['items'] = []
                else: value['coverage']['motion']['status'] = 'unreviewed'
                with self.assertRaises(ValueError): p.validate_plan(value)

    def test_not_applicable_requires_explicit_notes(self):
        value = plan()
        value['items'] = [i for i in value['items'] if i['category'] != 'motion']
        value['coverage']['motion'] = {'status': 'not-applicable', 'notes': 'Static print has no temporal behavior.'}
        p.validate_plan(value)
        value['coverage']['motion']['notes'] = ''
        with self.assertRaises(ValueError): p.validate_plan(value)

    def test_duplicates_unknown_probe_boolean_version_and_unsafe_actions_rejected(self):
        invalid = []
        v = plan(); v['items'].append(copy.deepcopy(v['items'][0])); invalid.append(v)
        v = plan(); v['items'][0]['probe']['kind'] = 'trust-me'; invalid.append(v)
        v = plan(); v['schema_version'] = True; invalid.append(v)
        v = plan(); v['items'][0]['probe']['actions'] = [{'type': 'evaluate', 'script': 'anything'}]; invalid.append(v)
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError): p.validate_plan(value)

    def test_strict_json_rejects_duplicate_keys_and_nan(self):
        for text in ('{"x":1,"x":2}', '{"x":NaN}'):
            (self.root / 'bad.json').write_text(text)
            with self.assertRaises(ValueError): p.load(self.root / 'bad.json')

    def test_symlink_and_traversal_references_fail(self):
        (self.root / 'link.png').symlink_to(self.root / 'render.png')
        for name in ('link.png', '../outside.png', '/absolute.png'):
            with self.subTest(name=name):
                with self.assertRaises(ValueError): p.reference(self.root, name)

    def test_required_marker_cannot_omit_binding(self):
        self.assertEqual(p.verify_run({'workflow': {'revision_skill': 'xenia-make-it-pop'}}, self.root)['status'], 'FAIL')
        self.assertEqual(p.verify_run({'workflow': {}}, self.root, True)['status'], 'FAIL')
        self.assertEqual(p.verify_run({'workflow': {}}, self.root)['status'], 'NOT_REQUIRED')

    def test_workflow_source_binding_must_match(self):
        self.record['workflow']['artifact_sources'] = [{'path': 'other.html', 'sha256': 'a' * 64}]
        self.assert_fails('artifact_sources')

    def test_cli_lock_refuses_to_rebaseline_and_verify_returns_nonzero(self):
        self.save('run.json', {'workflow': {}})
        args = [sys.executable, str(HELPER), 'lock', '--project', str(self.root), '--run', 'run.json', '--plan', 'plan.json', '--baseline', 'before.json']
        first = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stdout)
        locked = (self.root / 'run.json').read_bytes()
        again = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(locked, (self.root / 'run.json').read_bytes())
        check = subprocess.run([sys.executable, str(HELPER), 'verify', '--project', str(self.root), '--run', 'run.json'], capture_output=True, text=True)
        self.assertEqual(check.returncode, 1)

    def test_production_gate_cannot_waive_preservation(self):
        gate = ROOT / 'skills/xenia-production-gate/scripts/gate_tool.py'
        if not gate.exists():
            self.skipTest('production gate source unavailable in this focused checkout')
        self.save('run.json', {'workflow': {'revision_skill': 'xenia-make-it-pop'}})
        self.save('waivers.json', {'waivers': [{'code': 'preservation.failure', 'disposition': 'accepted', 'owner': 'critic', 'rationale': 'looks better'}]})
        out = self.root / 'gate.json'
        args = [sys.executable, str(gate), '--project', str(self.root), '--require-preservation', '--no-require-brief', '--no-require-inspect', '--no-require-critic', '--no-require-functional', '--waivers', str(self.root / 'waivers.json'), '--json-out', str(out)]
        result = subprocess.run(args, capture_output=True, text=True)
        # Explicit requirement also fails when the caller omits the run entirely.
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(out.read_text())
        self.assertTrue(any(i['code'] == 'preservation.failure' and not i['waived'] for i in report['issues']))

    def test_production_gate_recomputes_marked_runs_without_explicit_flag(self):
        gate_path = ROOT / 'skills/xenia-production-gate/scripts/gate_tool.py'
        spec = importlib.util.spec_from_file_location('preservation_gate_test', gate_path)
        gate = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = gate
        spec.loader.exec_module(gate)
        self.save('run.json', self.record)
        self.assertEqual(gate.preservation_issues(self.root / 'run.json', False, self.root), [])
        (self.root / 'source.html').write_text('new uninspected source')
        self.assertTrue(gate.preservation_issues(self.root / 'run.json', False, self.root))


if __name__ == '__main__':
    unittest.main()
