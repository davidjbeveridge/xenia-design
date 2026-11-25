#!/usr/bin/env python3
"""Local blinded UI pair review, leakage checks, and generator brief export."""
from __future__ import annotations
import argparse, hashlib, json, mimetypes, re, secrets, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

IMAGE_EXT = {'.png', '.jpeg', '.jpg', '.webp'}
RIGHTS = {'owned', 'licensed-commercial', 'authorized-private', 'reference-only'}
SPLITS = {'train', 'calibration', 'test'}
CAP = 1000
SCHEMA = 'xenia-taste-v1'
KEY = re.compile(r'[A-Za-z0-9._-]{1,100}\Z')

def load(source):
    source = Path(source).resolve()
    if source.stat().st_size > 2_000_000: raise ValueError('Manifest exceeds 2 MB')
    obj = [json.loads(line) for line in source.read_text().splitlines() if line.strip()] if source.suffix=='.jsonl' else json.loads(source.read_text())
    rows = obj.get('pairs') if isinstance(obj, dict) else obj
    if not isinstance(rows, list) or not 1 <= len(rows) <= CAP:
        raise ValueError('Expected 1 to 1,000 pairs')
    seen, groups, assets, pairs = set(), {}, {}, []
    for row in rows:
        if not isinstance(row, dict): raise ValueError('Pair must be an object')
        ident = row.get('id', row.get('pair_id'))
        fields = ['task_id','product_class','state','task','a','b']
        if not isinstance(ident,str) or not KEY.fullmatch(ident) or ident in seen:
            raise ValueError('Pair needs a unique portable id')
        seen.add(ident)
        if any(not isinstance(row.get(k),str) or not row[k].strip() or len(row[k])>1000 for k in fields):
            raise ValueError(f'{ident}: missing task, state, or image')
        split=row.get('split','calibration')
        group=row.get('group',row['task_id'])
        if split not in SPLITS or not isinstance(group,str) or not KEY.fullmatch(group):
            raise ValueError(f'{ident}: invalid split or group')
        for g in {'group:'+group,'task:'+row['task_id']}:
            if groups.setdefault(g,split)!=split:
                raise ValueError(f'{ident}: {g} crosses evaluation splits')
        rights=row.get('source_rights')
        if rights not in RIGHTS: raise ValueError(f'{ident}: declare source_rights')
        if rights in {'reference-only','authorized-private'} and split=='train':
            raise ValueError(f'{ident}: rights do not allow inclusion in training')
        if rights!='owned' and not row.get('source'):
            raise ValueError(f'{ident}: external assets need a provenance reference')
        paths={}
        for side in ('a','b'):
            p=(source.parent/row[side]).resolve()
            if not p.is_relative_to(source.parent) or not p.is_file() or p.suffix.lower() not in IMAGE_EXT or p.stat().st_size>8_388_608:
                raise ValueError(f'{ident}: invalid or out-of-root image')
            content=p.read_bytes()
            good=content.startswith(b'\x89PNG\r\n\x1a\n') if p.suffix.lower()=='.png' else content.startswith(b'\xff\xd8') if p.suffix.lower() in {'.jpg','.jpeg'} else len(content)>12 and content[:4]==b'RIFF' and content[8:12]==b'WEBP'
            if not good: raise ValueError(f'{ident}: image header does not match extension')
            digest=hashlib.sha256(content).hexdigest()
            if assets.setdefault(digest,split)!=split: raise ValueError(f'{ident}: image reused across evaluation splits')
            paths[side]=(p,digest)
        if paths['a'][1]==paths['b'][1]: raise ValueError(f'{ident}: identical image bytes')
        pairs.append({**row,'id':ident,'split':split,'group':group,'paths':paths})
    return pairs

def label(pair, payload, swapped=False):
    if not isinstance(payload,dict) or set(payload)-{'pair_id','winner','ship_a','ship_b','note'}:
        raise ValueError('Unexpected vote fields')
    winner=payload.get('winner')
    if winner not in ('a','b','tie','abstain') or not all(type(payload.get(k)) is bool or payload.get(k) is None for k in ('ship_a','ship_b')):
        raise ValueError('Invalid preference or ship decision')
    a,b=payload.get('ship_a'),payload.get('ship_b')
    note=payload.get('note','')
    if not isinstance(note,str) or len(note)>600: raise ValueError('Reason is limited to 600 characters')
    if swapped:
        a,b=b,a
        winner={'a':'b','b':'a'}.get(winner,winner)
    keys=('task_id','product_class','state','a','b','split','group','source_rights')
    return {'schema':SCHEMA,'pair_id':pair['id'],**{k:pair[k] for k in keys},'sha256_a':pair['paths']['a'][1],'sha256_b':pair['paths']['b'][1],'winner':winner,'ship_a':a,'ship_b':b,'note':note,'label_origin':'human'}

def brief(source, screen_id=None):
    source=Path(source)
    if source.stat().st_size>1_000_000:raise ValueError('Brief exceeds 1 MB')
    x=json.loads(source.read_text())
    screens=x.get('screens',x.get('surfaces'))
    if not isinstance(screens,list) or not screens or any(not isinstance(v,dict) or not v.get('id') for v in screens):
        raise ValueError('Brief requires a nonempty screens[] with stable IDs')
    if len({s['id'] for s in screens})!=len(screens):raise ValueError('Duplicate screen ids')
    selected=[s for s in screens if not screen_id or s['id']==screen_id]
    if not selected:raise ValueError('Unknown screen')
    return {'schema':'xenia-generation-brief-v1','project':x.get('project',x.get('name',x.get('product'))), 'requirement':'Generate a coherent design system before individual variants. Produce two visual directions for each requested same task and state without changing business meaning. Keep component and screen coverage explicit. Concepts are not implemented interfaces or proof of behavior.','context':{k:v for k,v in x.items() if k not in ('screens','surfaces')},'deliverables':{'system':['palette and type tokens','spacing, surface and elevation rules','icon family','table and status patterns','motion and reduced-motion rules'],'screens':selected,'review':['compare same-task variants with separate ship decisions','render actual implementation before QA','verify keyboard, responsive and interaction states separately']}}
def coverage(source, evidence):
    intent=brief(source)
    ev=Path(evidence)
    if ev.stat().st_size>2_000_000:raise ValueError('Evidence exceeds 2 MB')
    record=json.loads(ev.read_text())
    rows=record.get('renders')
    system=record.get('design_system_revision')
    if not isinstance(rows,list) or not isinstance(system,str) or not system.strip():
        raise ValueError('Evidence needs design_system_revision and renders[]')
    targets={}
    for s in intent['deliverables']['screens']:
        for st in s.get('states',[]):
            targets[(s['id'],st)]=set(s.get('components',[]))
    if not targets:raise ValueError('Brief has no screen states')
    proof={}
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Invalid render')
        key=(row.get('screen_id'),row.get('state'))
        if key not in targets:raise ValueError('Render is not in brief scope')
        if row.get('design_system_revision')!=system:raise ValueError('Mixed design system revisions')
        if row.get('kind')!='rendered':continue
        path=(ev.parent/row.get('image','')).resolve()
        if not path.is_relative_to(ev.resolve().parent) or not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
            raise ValueError('Missing or out-of-root render')
        components=row.get('components',[])
        if not isinstance(components,list) or not set(components)<=targets[key]:
            raise ValueError('Unknown component on render')
        proof.setdefault(key,set()).update(components)
    missing=[{'screen_id':s,'state':t,'missing_components':sorted(c-proof.get((s,t),set())),'no_render':(s,t) not in proof}
             for (s,t),c in targets.items() if (s,t) not in proof or c-proof.get((s,t),set())]
    return {'design_system_revision':system,'expected_states':len(targets),'complete_states':len(targets)-len(missing),'missing':missing,'meaning':'rendered evidence coverage only; not a proof of usability'}

def serve(pairs, output, port):
    token=secrets.token_urlsafe(30)
    root=Path(__file__).parent
    page=(root/'review.html').read_text().replace('__TOKEN__',token)
    mapping={p['id']:p for p in pairs}
    order={p['id']:hashlib.sha256((token+p['id']).encode()).digest()[0]%2==1 for p in pairs}
    lock=threading.Lock()
    output=Path(output).expanduser().absolute()
    if output.exists() and not output.is_file(): raise ValueError('Output path must be a file')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):return
        def send(self,code,body,type_):
            if isinstance(body,str):body=body.encode()
            self.send_response(code);self.send_header('Content-Type',type_)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(body)
        def json(self,code,data):self.send(code,json.dumps(data,ensure_ascii=False),'application/json; charset=utf-8')
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.json(403,{'error':'Invalid host'})
            p=urlsplit(self.path).path
            if p=='/':return self.send(200,page,'text/html; charset=utf-8')
            if p=='/pairs':return self.json(200,[{k:x[k] for k in ['id','task','state','product_class']} for x in pairs])
            m=re.fullmatch(r'/image/([A-Za-z0-9._-]+)/(a|b)',p)
            if m and m[1] in mapping:
                ident,side=m.groups()
                canonical={'a':'b','b':'a'}[side] if order[ident] else side
                img,digest=mapping[ident]['paths'][canonical]
                if not img.is_file() or img.stat().st_size>8_388_608:return self.json(409,{'error':'Image changed'})
                data=img.read_bytes()
                if hashlib.sha256(data).hexdigest()!=digest:return self.json(409,{'error':'Image changed'})
                return self.send(200,data,mimetypes.guess_type(img)[0] or 'application/octet-stream')
            return self.json(404,{'error':'Not found'})
        def do_POST(self):
            origin=f'http://127.0.0.1:{self.server.server_port}'
            if self.path!='/label' or self.headers.get('Host')!=origin.removeprefix('http://') or self.headers.get('Origin')!=origin or self.headers.get('X-Xenia-Token')!=token:
                return self.json(403,{'error':'Local label token required'})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096:raise ValueError('Request too large')
                payload=json.loads(self.rfile.read(size))
                if not isinstance(payload,dict):raise ValueError('Expected a vote object')
                ident=payload.get('pair_id')
                if not isinstance(ident,str) or ident not in mapping:raise ValueError('Unknown pair id')
                row=label(mapping[ident],payload,order[ident])
                with lock:
                    output.parent.mkdir(parents=True,exist_ok=True)
                    import os
                    fd=os.open(output,os.O_CREAT|os.O_WRONLY|os.O_APPEND,0o600)
                    with os.fdopen(fd,'a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
                self.json(201,{'saved':True})
            except (ValueError,KeyError,TypeError,OSError):self.json(400,{'error':'Vote not saved. Recheck the choices and output path.'})
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'Xenia review: http://127.0.0.1:{server.server_port}/',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('validate');q.add_argument('manifest')
    q=sub.add_parser('serve');q.add_argument('manifest');q.add_argument('--out',required=True);q.add_argument('--port',type=int,default=4178)
    q=sub.add_parser('brief');q.add_argument('manifest');q.add_argument('--screen')
    q=sub.add_parser('coverage');q.add_argument('manifest');q.add_argument('evidence')
    o=p.parse_args()
    try:
        if o.cmd=='brief':print(json.dumps(brief(o.manifest,o.screen),indent=2,ensure_ascii=False));return
        if o.cmd=='coverage':
            r=coverage(o.manifest,o.evidence);print(json.dumps(r,indent=2));return 1 if r['missing'] else 0
        pairs=load(o.manifest)
        if o.cmd=='validate':print(json.dumps({'pair_count':len(pairs),'splits':{s:sum(x['split']==s for x in pairs) for s in sorted(SPLITS)},'verified':'manifest paths, rights and split isolation'}));return
        serve(pairs,o.out,o.port)
    except (OSError,ValueError,TypeError) as exc:p.exit(2,str(exc)+'\n')
if __name__=='__main__':raise SystemExit(main())
