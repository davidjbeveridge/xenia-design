"""Integration regressions found in review, distinct from author unit tests."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/xenia-design-director'))
from runtime.packets import build_context_packet, HostAdapter, PacketOverflow, AdapterError
from runtime.preferences import default_document, apply_edit, undo, reset, export_document, reload_document


class RuntimeBoundaries(unittest.TestCase):
    def test_whole_packet_token_limit_includes_constraints(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(PacketOverflow):
                build_context_packet(root, [], 'small objective', ['constraint '*2000], {}, [],
                                     tokenizer=lambda text:len(text.split()),target_tokens=100,ceiling_tokens=200)

    def test_direct_host_frontier_requires_failure(self):
        with tempfile.TemporaryDirectory() as root:
            packet=build_context_packet(root, [], 'objective', [], {}, [])
            for model in ['gpt-6-astra','gpt-5.6-sol']:
                with self.subTest(model=model),self.assertRaises(AdapterError):
                    HostAdapter().emit_request(packet,model=model)

    def test_host_tampering_and_unknown_usage(self):
        with tempfile.TemporaryDirectory() as root:
            packet=build_context_packet(root, [], 'objective', [], {}, [])
            host=HostAdapter();request=host.emit_request(packet,model='gpt-5.6-luna')
            response={'packet_hash':request.packet_hash,'completed':True,'text':'ok','telemetry':{}}
            self.assertIsNone(host.accept_response(request,response).telemetry.total_tokens)
            packet['constraints'].append('changed')
            with self.assertRaises(AdapterError):host.accept_response(request,response)

    def test_null_and_reset_roundtrip(self):
        doc=default_document();doc['custom']={'keep':'identity'}
        doc=apply_edit(doc,scope='theme',token='spacing',value=None)
        edited=apply_edit(doc,scope='theme',token='spacing',value=24)
        self.assertEqual(undo(edited),doc)
        self.assertEqual(undo(reset(doc,'theme')),doc)
        self.assertEqual(reload_document(export_document(doc)),doc)
