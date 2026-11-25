import importlib.util, json, os, subprocess, sys, tempfile, unittest, urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[1]
D=R/'skills/xenia-visual-taste'
def import_script(name):
    spec=importlib.util.spec_from_file_location(name,D/'scripts'/f'{name}.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
lab=import_script('taste_lab')
score=import_script('score')
manifest=D/'examples/demo/manifest.jsonl'
class TasteLab(unittest.TestCase):
    def test_demo_split_and_mapping(self):
        pair=lab.load(manifest)[0]
        a=lab.label(pair,{'winner':'a','ship_a':False,'ship_b':True},True)
        self.assertEqual((a['winner'],a['ship_a'],a['ship_b']),('b',True,False))
        self.assertEqual(a['schema'],'xenia-taste-v1')
    def test_prevent_reused_image_across_tasks_and_training_rights(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            row=json.loads(manifest.read_text().splitlines()[0])
            for side in 'ab':(p/row[side]).write_bytes((manifest.parent/row[side]).read_bytes())
            second={**row,'id':'other','task_id':'other-task','split':'test'}
            m=p/'manifest.json';m.write_text(json.dumps([row,second]))
            with self.assertRaisesRegex(ValueError,'image reused'):lab.load(m)
            m.write_text(json.dumps([{**row,'source_rights':'reference-only','split':'train','source':'https://example.com'}]))
            with self.assertRaisesRegex(ValueError,'do not allow'):lab.load(m)
    def test_brief_and_stats(self):
        data=lab.brief(D/'examples/tradeassembly-studio/brief.json','strategy-research')
        self.assertEqual(data['project'],'TradeAssembly Studio')
        self.assertEqual(len(data['deliverables']['screens']),1)
        labels=[{'label_origin':'human','split':'test','pair_id':'p','winner':'a','ship_a':False,'ship_b':True}]
        m=score.evaluate(labels,[{'pair_id':'p','winner':'abstain','shippable':{'A':'yes','B':'yes'}}])
        self.assertEqual(m['preference_coverage'],0)
        self.assertEqual(m['counts']['false_ship'],1)
    def test_coverage_rejects_concept_and_mixed_theme(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            screen={'id':'review','states':['ready'],'components':['actions']}
            brief=p/'brief.json'; brief.write_text(json.dumps({'screens':[screen]}))
            e=p/'proof.json'
            row={'screen_id':'review','state':'ready','design_system_revision':'v1','kind':'concept'}
            e.write_text(json.dumps({'design_system_revision':'v1','renders':[row]}))
            self.assertEqual(lab.coverage(brief,e)['complete_states'],0)
            row.update(kind='rendered',image='shot.png',components=['actions'])
            (p/'shot.png').write_bytes((manifest.parent/'review-a.png').read_bytes())
            e.write_text(json.dumps({'design_system_revision':'v1','renders':[row]}))
            self.assertEqual(lab.coverage(brief,e)['complete_states'],1)
            row['design_system_revision']='v2'
            e.write_text(json.dumps({'design_system_revision':'v1','renders':[row]}))
            with self.assertRaisesRegex(ValueError,'Mixed'):lab.coverage(brief,e)
    def test_real_HTTP_requires_origin_and_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'labels.jsonl'
            proc=subprocess.Popen([sys.executable,str(D/'scripts/taste_lab.py'),'serve',str(manifest),'--port','0','--out',str(out)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                url=proc.stdout.readline().strip().split()[-1].rstrip('/')
                html=urllib.request.urlopen(url,timeout=3).read().decode()
                token=html.split("token='",1)[1].split("'",1)[0]
                pair=json.load(urllib.request.urlopen(url+'/pairs',timeout=3))[0]
                vote=json.dumps({'pair_id':pair['id'],'winner':'tie','ship_a':False,'ship_b':False}).encode()
                def request(origin):
                    return urllib.request.Request(url+'/label',vote,{'Origin':origin,'X-Xenia-Token':token,'Content-Type':'application/json'})
                with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(request('http://127.0.0.1:1'),timeout=3)
                self.assertEqual(cm.exception.code,403);cm.exception.close()
                with urllib.request.urlopen(request(url),timeout=3) as r:self.assertEqual(r.status,201)
                self.assertEqual(json.loads(out.read_text())['winner'],'tie')
            finally:
                proc.terminate();proc.communicate(timeout=3)
if __name__=='__main__':unittest.main()
