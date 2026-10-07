"""Real browser regression: original identity and motion must survive together."""
from functools import partial
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

from test_preservation import ROOT, p, plan

CAPTURE = ROOT / 'skills/xenia-make-it-pop/scripts/capture-preservation.mjs'


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(shutil.which('node') and os.environ.get('XENIA_NODE_MODULES_ROOT'), 'configured Playwright unavailable; browser preservation not exercised')
class PreservationBrowserTests(unittest.TestCase):
    def test_preserved_site_passes_but_identity_restoration_without_motion_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'index.html'
            source.write_text('''<!doctype html><html><head><title>Preservation fixture</title>
<style>body {background:rgb(20,30,40);color:white;font-family:sans-serif} #scene{width:120px;height:100px;background:#111;position:relative} #moving{width:25px;height:25px;background:white;animation:travel 800ms linear infinite alternate} @keyframes travel{from{transform:translateX(0)}to{transform:translateX(90px)}} @media(prefers-reduced-motion:reduce){#moving{animation:none}}</style>
</head><body><img id="logo" src="logo.svg" width="80" height="40" alt="Original identity"><h1>Real service</h1><a id="contact" href="#details">Contact</a><button id="toggle">Details</button><div id="result">Closed</div><div id="scene"><div id="moving"></div></div><div id="details">Contact details</div><script>document.querySelector('#toggle').onclick=()=>document.querySelector('#result').textContent='Open';</script></body></html>''', encoding='utf-8')
            (root / 'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"><path d="M0 0h80v40H0z" fill="white"/><text x="5" y="25">ORIGINAL</text></svg>')
            protection = plan()
            (root / 'plan.json').write_text(json.dumps(protection))
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root)))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def capture(phase, directory):
                    result = subprocess.run(['node', str(CAPTURE), '--project', str(root), '--url', f'http://127.0.0.1:{server.server_port}', '--out', directory, '--plan', 'plan.json', '--phase', phase, '--sources', 'index.html,logo.svg'], capture_output=True, text=True, timeout=90)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return p.reference(root, directory + '/observation.json')
                before = capture('baseline', 'before')
                after = capture('candidate', 'after')
                plan_ref = p.reference(root, 'plan.json')
                record = {'workflow': {'revision_skill': 'xenia-make-it-pop', 'preservation': {'plan': plan_ref, 'baseline': before, 'candidate': after}}}
                def reviewed():
                    b = record['workflow']['preservation']
                    review = {key: b[key] for key in ('plan', 'baseline', 'candidate')}
                    review['items'] = [{'id': i['id'], 'context': 'desktop', 'reviewer': 'synthetic test fixture', 'status': 'preserved', 'finding': 'Synthetic review to exercise mechanical acceptance, not a claim of real artistic assessment.'} for i in protection['items']]
                    (root / 'review.json').write_text(json.dumps(review))
                    b['review'] = p.reference(root, 'review.json')
                reviewed()
                result = p.verify_run(record, root)
                self.assertEqual(result['status'], 'PASS', result)
                baseline = p.load(root / 'before/observation.json')
                self.assertTrue(baseline['discovery']['desktop']['identity_assets'])
                self.assertTrue(baseline['discovery']['desktop']['motion']['animations'])
                # Brand and palette remain byte-for-byte unchanged. Motion is lost.
                source.write_text(source.read_text().replace('animation:travel 800ms linear infinite alternate', 'animation:none'))
                record['workflow']['preservation']['candidate'] = capture('candidate', 'no-motion')
                reviewed()  # Even an erroneously favorable review cannot hide stopped pixels.
                result = p.verify_run(record, root)
                self.assertEqual(result['status'], 'FAIL', result)
                self.assertTrue(any('motion stopped' in e for e in result['errors']), result)
                self.assertFalse(any('protected sha256 changed' in e or 'protected color changed' in e for e in result['errors']))
                # The historical source and frame evidence remain verifiable after edits.
                p.validate_observation(root, before, plan_ref, protection, 'baseline')
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == '__main__':
    unittest.main()
