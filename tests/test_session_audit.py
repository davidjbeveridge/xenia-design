import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/xenia-design-director/scripts/session_audit.py'
spec = importlib.util.spec_from_file_location('session_audit', SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class AuditTests(unittest.TestCase):
    def run_records(self, rows, private=False, tail=b''):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.jsonl'; out=Path(tmp)/'out'
            rows=[{'type':'session_meta','payload':{'id':'fixture'}},*rows]
            path.write_bytes(b''.join((json.dumps(r)+'\n').encode() for r in rows)+tail)
            result=audit.audit(path,out,private)
            files={p.name:p.read_text() for p in (out/'fixture').iterdir()}
            return result,files

    def test_usage_deduplicates_response_and_ignores_cumulative_mirror(self):
        record={'type':'token_usage_record','payload':{'turn_id':'t','response_id':'r','usage':{'input_tokens':100,'cached_input_tokens':80,'output_tokens':5,'reasoning_output_tokens':2,'total_tokens':105}}}
        result,_=self.run_records([
            {'type':'turn_context','payload':{'turn_id':'t','model':'small','effort':'low'}}, record,record,
            {'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':100,'total_tokens':105}}}}])
        self.assertEqual(result['usage']['total_tokens'],105)
        self.assertEqual(result['usage']['input_tokens'],100)
        self.assertEqual(result['usage_sources'],{'response-record':1})

    def test_legacy_deltas_ignore_duplicate_events_and_handle_reset(self):
        def event(n):return {'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':n,'total_tokens':n}}}}
        result,_=self.run_records([event(20),event(20),event(30),event(5)])
        self.assertEqual(result['usage']['total_tokens'],35)

    def test_model_assignment_follows_context_not_final_turn_setting(self):
        def ctx(m):return {'type':'turn_context','payload':{'turn_id':'t','model':m,'effort':'low'}}
        def usage(r):return {'type':'token_usage_record','payload':{'turn_id':'t','response_id':r,'usage':{'input_tokens':3,'total_tokens':3}}}
        result,_=self.run_records([ctx('first'),usage('a'),ctx('second'),usage('b')])
        self.assertEqual(result['usage_by_model']['first/low']['total_tokens'],3)
        self.assertEqual(result['usage_by_model']['second/low']['total_tokens'],3)

    def test_operation_and_call_inventories_separate_and_private_content_opt_in(self):
        rows=[{'type':'response_item','payload':{'type':'custom_tool_call','call_id':'c','name':'exec','input':'tools.exec_command({cmd:"private fixture"})'}},
              {'type':'event_msg','payload':{'type':'item_completed','item':{'type':'FileChange','id':'op','changes':'private fixture test file'}}}]
        result,files=self.run_records(rows)
        self.assertEqual(result['tool_calls'],1);self.assertEqual(result['runtime_operations'],1)
        self.assertEqual(result['runtime_categories'],{'source-edit':1})
        self.assertNotIn('private fixture',''.join(files.values()))
        _,files=self.run_records(rows,True)
        self.assertIn('private fixture',files['operations.csv'])

    def test_duplicate_completion_records_count_once(self):
        row={'type':'event_msg','payload':{'type':'item_completed','item':{'type':'ImageView','id':'one','path':'render.png'}}}
        result,_=self.run_records([row,row]);self.assertEqual(result['runtime_operations'],1)

    def test_trailing_partial_line_is_explicitly_reported(self):
        result,_=self.run_records([],tail=b'{"type":')
        self.assertTrue(result['trailing_partial_line_ignored'])

    def test_malformed_complete_record_is_not_silently_dropped(self):
        with self.assertRaises(json.JSONDecodeError):self.run_records([],tail=b'not json\n')
