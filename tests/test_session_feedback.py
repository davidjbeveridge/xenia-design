import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('session_feedback', ROOT / 'skills/xenia-design-director/scripts/session_feedback.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def sample():
    return dict(version=1, session_key='opaque-1', summary='Review of bounded experiment.', outcome='Kept stronger direction', corrections=[dict(category='composition',observation='Even weighting',improvement='Increase focus',evidence='comparison-01')], operations={'iterations':2},model_usage={'input_tokens':100},next_experiment='Compare focal hierarchies.')


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.config=dict(version=1,repository='owner/repo',outbox=str(self.base/'out'),auto_submit=True,authorized=True)
        self.url='https://github.com/owner/repo/issues/4'
        self.calls=[]

    def runner(self, *responses):
        queue=list(responses)
        def run(argv, **kwargs):
            self.calls.append(argv)
            self.assertNotIn('shell',kwargs)
            response=queue.pop(0)
            if isinstance(response,Exception):raise response
            return subprocess.CompletedProcess(argv,0,response,'')
        return run

    def remote(self,body=None,url=None):
        return json.dumps([[dict(body=body or M.marker(sample(),'owner/repo'),html_url=url or self.url,state='closed')]])

    def test_create_receipt_and_sent_short_circuit(self):
        result=M.finalize(sample(),self.config,runner=self.runner('[[]]',self.url))
        self.assertEqual(result,'created:'+self.url)
        record=json.loads(next((self.base/'out/sent').glob('*.json')).read_text())
        self.assertEqual(record['status'],'sent');self.assertEqual(record['url'],self.url)
        changed=sample();changed['summary']='Edited summary'
        self.assertEqual(M.finalize(changed,self.config,runner=self.runner()),result)
        self.assertEqual(len(self.calls),2)
        revisions=list((self.base/'out/revisions').glob('*/*.json'))
        self.assertEqual(json.loads(revisions[0].read_text())['summary'],'Edited summary')

    def test_closed_duplicate_matches_marker_across_pages(self):
        pages=json.loads(self.remote());pages.insert(0,[{'body':'unrelated','html_url':self.url}])
        result=M.finalize(sample(),self.config,runner=self.runner(json.dumps(pages)))
        self.assertEqual(result,'duplicate:'+self.url)
        self.assertIn('--slurp',self.calls[0]);self.assertIn('--paginate',self.calls[0])

    def test_unrelated_issue_does_not_suppress_creation(self):
        result=M.finalize(sample(),self.config,runner=self.runner(self.remote('unrelated'),self.url))
        self.assertEqual(result,'created:'+self.url)

    def test_mismatched_remote_destination_blocks(self):
        result=M.finalize(sample(),self.config,runner=self.runner(self.remote(url='https://github.com/other/repo/issues/4')))
        self.assertTrue(result.startswith('failed:'));self.assertEqual(len(self.calls),1)

    def test_timeout_reconciles_without_second_create(self):
        result=M.finalize(sample(),self.config,runner=self.runner('[[]]',subprocess.TimeoutExpired('gh',15),self.remote()))
        self.assertEqual(result,'reconciled:'+self.url)

    def test_uncertain_retry_never_recreates(self):
        result=M.finalize(sample(),self.config,runner=self.runner('[[]]',subprocess.TimeoutExpired('gh',15),'[[]]'))
        self.assertTrue(result.startswith('failed:'))
        record=json.loads(next((self.base/'out/failed').glob('*.json')).read_text())
        self.assertEqual(record['status'],'uncertain')
        result=M.finalize(sample(),self.config,runner=self.runner('[[]]'))
        self.assertTrue(result.startswith('failed:'))
        self.assertEqual(sum('create' in c for c in self.calls),1)
        result=M.finalize(sample(),self.config,runner=self.runner(self.remote()))
        self.assertEqual(result,'duplicate:'+self.url)

    def test_lookup_failure_is_retryable_without_lost_reflection(self):
        result=M.finalize(sample(),self.config,runner=self.runner(subprocess.TimeoutExpired('gh',15)))
        self.assertTrue(result.startswith('failed:'))
        result=M.finalize(sample(),self.config,runner=self.runner('[[]]',self.url))
        self.assertEqual(result,'created:'+self.url)

    def test_no_auth_no_network(self):
        config=dict(self.config,auto_submit=False,authorized=False)
        result=M.finalize(sample(),config,submit=True,runner=self.runner())
        self.assertTrue(result.startswith('failed:'));self.assertFalse(self.calls)

    def test_local_default_no_network(self):
        config=dict(self.config,repository='',auto_submit=False,authorized=False)
        self.assertTrue(M.finalize(sample(),config,runner=self.runner()).startswith('pending:'))

    def test_outbox_lock_is_os_released(self):
        out=self.base/'out'
        with M._lock(out):
            with self.assertRaises(M.FeedbackError):M.enqueue(sample(),out,'owner/repo')
        M.enqueue(sample(),out,'owner/repo')

    def test_wrong_config_destination_rejected(self):
        path=M.enqueue(sample(),self.base/'out','owner/repo')
        with self.assertRaises(M.FeedbackError):M.submit_pending(path,dict(self.config,repository='other/repo'),runner=self.runner())

    def test_invalid_pages_fail_closed(self):
        for data in ['{}','[{}]','[[1]]','not json','[[{"body":42}]]']:
            with self.subTest(data=data):
                result=M.finalize(sample(),self.config,runner=self.runner(data))
                self.assertTrue(result.startswith('failed:'))

    def test_schema_limits_and_sensitive_fields(self):
        for field,value in [('version',True),('summary','x'*4001),('summary','ghp_'+'a'*30),('summary','/tmp/customer.json'),('summary','contact user@example.org'),('summary','@someone'),('operations',{'count':float('nan')}),('model_usage',{'count':10**1000}),('operations',{'password':'abc'}),('operations',{str(i):i for i in range(33)})]:
            with self.subTest(field=field,value=str(value)[:30]):
                data=sample();data[field]=value
                self.assertTrue(M.validate_feedback(data)['errors'])
        data=sample();data['transcript']='private'
        self.assertTrue(M.validate_feedback(data)['errors'])

    def test_injection_is_literal_argv(self):
        data=sample();data['summary']='Literal $(touch nope); `echo nope`'
        M.finalize(data,self.config,runner=self.runner('[[]]',self.url))
        command=self.calls[-1]
        self.assertEqual(command[:3],['gh','issue','create'])
        self.assertIn(data['summary'],command[command.index('--body')+1])

    def test_config_rejects_boolean_version_and_auto_without_authority(self):
        for config in [dict(self.config,version=True),dict(self.config,authorized=False),dict(self.config,repository='-bad/repo')]:
            with self.assertRaises(M.FeedbackError):M.validate_config(config)

    def test_render_does_not_require_config(self):
        path=self.base/'reflection.json';path.write_text(json.dumps(sample()))
        self.assertEqual(M.main(['render',str(path),'--config',str(self.base/'absent')]),0)
