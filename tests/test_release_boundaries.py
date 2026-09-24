from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
import test_design_workflow as fixtures
sys.path.insert(0, str(fixtures.ROOT / 'skills/xenia-design-director'))
from runtime.adapter_registry import register_adapter_actions
from runtime.engine import Runtime

W, ROOT = fixtures.W, fixtures.ROOT

class ReleaseBoundaryTests(unittest.TestCase):
    def test_optional_visible_placeholder_is_not_production_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            w = fixtures.WorkflowTests().complete(temp)
            w['assets'] = [{'id': 'photo', 'medium': 'image', 'required': False, 'status': 'placeholder',
                            'purpose': 'example', 'meaning': 'context', 'rights': 'cleared',
                            'label': 'Image to be replaced', 'replacement_brief': 'Approved workplace image',
                            'evidence': ['proof']}]
            self.assertTrue(any('unfinished' in e for e in W.validate_workflow(w, True, temp)['errors']))
            w['assets'][0]['status'] = 'omitted'
            self.assertEqual(W.validate_workflow(w, True, temp)['errors'], [])

    def test_concept_and_prototype_reports_do_not_claim_production(self):
        gate = fixtures.load('release_gate', 'skills/xenia-production-gate/scripts/gate_tool.py')
        result = {'status': 'PASS', 'critic_score': 9.2, 'functional': {'passed': 1, 'total': 1},
                  'summary': {'active_failures': 0, 'active_warnings': 0, 'waived': 0}, 'issues': []}
        for stage in ('concept', 'prototype'):
            text = gate.markdown_report(dict(result, delivery_stage=stage))
            self.assertIn('**Delivery stage:** ' + stage, text)
            self.assertIn('not production readiness', text)

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    def test_missing_native_slide_package_blocks_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'node_modules').mkdir()
            (root / 'deck.json').write_text(json.dumps({'identity': {'font': 'Arial'}, 'slides': [{'layout': 'title', 'title': 'Example'} for _ in range(6)]}))
            intent = {'schema_version': 1, 'audience': 'users', 'outcome': 'artifact', 'ambition': 'standard',
                      'identity_fidelity': 'strict', 'experience_freedom': 'constrained', 'media': ['slides'],
                      'constraints': ['bounded'], 'claims': [], 'preferences': {}, 'protected_strengths': [],
                      'representation_constraints': {}}
            stage = {'schema_version': 1, 'id': 'slides-export', 'deps': [], 'inputs': ['deck.json'],
                     'execution_class': 'deterministic', 'budget': {'max_active_seconds': 60, 'max_attempts': 1},
                     'outputs': ['slides/deck.pptx', 'slides/deck.pptx.inspect.ndjson', 'slides/receipt.json', *[f'slides/slide-{i}.png' for i in range(1, 7)]],
                     'checks': ['slides-ooxml', 'slides-receipt'], 'status': 'ready'}
            run = Runtime(root, 'missing-package')
            register_adapter_actions(run, {'node_path': shutil.which('node'), 'node_modules_root': str(root / 'node_modules')})
            run.init(intent, [stage])
            with self.assertRaisesRegex(ValueError, 'artifact-tool'):
                run.execute('slides-export', 'slides-export', {'spec': 'deck.json'})
            self.assertFalse((root / 'slides/deck.pptx').exists())
