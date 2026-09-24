from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/xenia-design-director'))
from runtime.actions import register_default_actions
from runtime.engine import Runtime
from runtime.packets import HostAdapter, AdapterError, build_context_packet, packet_hash, model_visible_payload

AUTHORITY = {'approved': True, 'model': 'gpt-6-astra', 'rationale': 'Explicit task-level authorization for design judgment'}
INTENT = {'schema_version': 1, 'audience': 'users', 'outcome': 'artifact', 'ambition': 'showcase',
          'identity_fidelity': 'strict', 'experience_freedom': 'broad', 'media': ['web'],
          'constraints': ['bounded'], 'claims': [], 'preferences': {}, 'protected_strengths': [], 'representation_constraints': {}}
STAGE = {'schema_version': 1, 'id': 'review', 'deps': [], 'inputs': [], 'execution_class': 'host',
         'budget': {'max_active_seconds': 30, 'max_attempts': 2}, 'outputs': ['out.json'], 'checks': ['json-valid'], 'status': 'ready'}

class QualityRequestPathTests(unittest.TestCase):
    def test_request_and_accept_preserve_authority_and_unknown_actual_effort(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review the design', [], {}, [], quality_authorization=AUTHORITY)
            runtime = Runtime(temp, 'quality'); register_default_actions(runtime); runtime.init(INTENT, [STAGE])
            request = runtime.request('review', packet, model='gpt-6-astra', routing_task='visual-critique')
            self.assertIsNone(request['failure_record'])
            self.assertEqual(request['requested_effort'], 'high')
            self.assertEqual(request['packet']['quality_authorization'], AUTHORITY)
            Path(temp, 'out.json').write_text('{"review":"observed"}')
            response = {'completed': True, 'packet_hash': packet['packet_hash'], 'text': 'review', 'telemetry': {'actual_model': 'gpt-6-astra'}}
            receipt = runtime.accept('review', response)
            self.assertEqual(receipt['status'], 'passed')
            self.assertIsNone(receipt['usage']['actual_effort'])
            self.assertEqual(receipt['usage']['requested_effort'], 'high')

    def test_adapter_rejects_mismatch_or_revoked_authority_without_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review', [], {}, [], quality_authorization=AUTHORITY)
            with self.assertRaises(AdapterError): HostAdapter().emit_request(packet, model='gpt-5.6-sol')
            packet['quality_authorization']['approved'] = False; packet['packet_hash'] = packet_hash(packet)
            with self.assertRaises(AdapterError): HostAdapter().emit_request(packet, model='gpt-6-astra')

    def test_authority_counts_toward_packet_budgets(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = build_context_packet(temp, [], 'Review', [], {}, [], quality_authorization=AUTHORITY, tokenizer=len, target_tokens=4000, ceiling_tokens=8000)
            visible = json.dumps(model_visible_payload(packet), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
            self.assertEqual(packet['budgets']['token_counts'], len(visible))
            self.assertIn('quality_authorization', visible)

    def test_cli_packet_and_request_expose_quality_routing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cli = ROOT / 'skills/xenia-design-director/scripts/xenia.py'
            base = [sys.executable, str(cli), '--project', temp, '--run-id', 'quality', '--json']
            init = root / 'init.json'; init.write_text(json.dumps({'intent': INTENT, 'stages': [STAGE]}))
            spec = root / 'spec.json'; spec.write_text(json.dumps({'objective': 'Review', 'files': [], 'constraints': [], 'output_contract': {}, 'checks': [], 'quality_authorization': AUTHORITY}))
            for args in (['init', str(init)], ['packet', str(spec), 'packet.json', '--tokenizer', 'none'], ['request', 'review', str(root / 'packet.json'), '--model', 'gpt-6-astra', '--routing-task', 'visual-critique']):
                result = subprocess.run(base + args, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)['requested_effort'], 'high')
