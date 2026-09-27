from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/xenia-design-director'))
from runtime.packets import choose_route, AdapterError

class QualityRoutingTests(unittest.TestCase):
    def test_design_judgment_uses_high_reasoning(self):
        for task in ('art-direction', 'visual-critique', 'design-diagnosis'):
            self.assertEqual(choose_route(task=task).requested_effort, 'high')

    def test_frontier_does_not_require_manufactured_failure(self):
        authority = {'approved': True, 'model': 'gpt-6-astra', 'rationale': 'User authorized high-quality review'}
        result = choose_route(task='frontier', requested_model='gpt-6-astra', quality_authorization=authority)
        self.assertEqual(result.requested_model, 'gpt-6-astra')
        self.assertEqual(result.requested_effort, 'high')
        self.assertIsNone(result.failure_record)

    def test_legacy_unapproved_frontier_is_still_blocked(self):
        with self.assertRaises(AdapterError): choose_route(task='frontier')
        self.assertEqual(choose_route(task='frontier', frontier_failure='documented failure').route, 'frontier')

    def test_mismatched_or_incomplete_authorization_is_rejected(self):
        for value in ({'approved': True}, {'approved': 'true', 'model': 'gpt-6-astra', 'rationale': 'x'}, {'approved': True, 'model': 'other', 'rationale': 'x'}):
            with self.assertRaises(AdapterError):
                choose_route(task='frontier', requested_model='gpt-6-astra', quality_authorization=value)

    def test_local_model_is_not_silently_changed(self):
        result = choose_route(task='visual-critique', execution_class='local', requested_model='configured-local')
        self.assertEqual(result.requested_model, 'configured-local')
        self.assertEqual(result.requested_effort, 'high')
