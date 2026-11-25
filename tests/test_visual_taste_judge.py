import contextlib
import base64
import hashlib
import http.server
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/xenia-visual-taste/scripts/judge.py"

def png(rgb):
    def chunk(t, value):
        return struct.pack(">I", len(value)) + t + value + struct.pack(">I", zlib.crc32(t + value))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" + bytes(rgb))) + chunk(b"IEND", b""))

def vote(winner="left", left="yes", right="no"):
    return {"winner": winner, "left": {"shippable": left, "evidence": ["Left action label is visible."]},
            "right": {"shippable": right, "evidence": ["Right has a smaller target."]},
            "rationale": "The task-specific action is easier to find."}

@contextlib.contextmanager
def model_server(responses):
    captured = []
    class Model(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            captured.append((self.path, self.headers.get("Authorization"), body))
            item = responses[len(captured)-1]
            if isinstance(item, int):
                self.send_response(item)
                if item in (301, 302, 303, 307, 308):
                    self.send_header("Location", "https://example.com/v1/chat/completions")
                self.end_headers()
                return
            content = item if isinstance(item, str) else json.dumps(item)
            payload = json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": content}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1/chat/completions", captured
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)

class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.a = self.root / "a.png"
        self.b = self.root / "b.png"
        self.a.write_bytes(png((255, 0, 0)))
        self.b.write_bytes(png((0, 0, 255)))

    def cli(self, url, *more):
        env = {**os.environ, "XENIA_VISION_API_KEY": "test-only-token",
               "HTTP_PROXY": "http://127.0.0.1:1", "HTTPS_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}
        return subprocess.run([sys.executable, str(SCRIPT), "--url", url, "--model", "test-vision",
                       "--class", "commerce", "--task", "Locate the main action.", "--state", "empty cart",
                       "--a", str(self.a), "--b", str(self.b), "--timeout", "3", *more],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, env=env)

    def test_real_http_reverses_images_and_maps_verdicts(self):
        with model_server([vote(), vote("right", "no", "yes")]) as (u, got):
            r = self.cli(u, "--context", '{"tokens":["contrast"]}', "--evidence", "Both are from the same route.",
                         "--evidence-image", str(self.a), "--response-mode", "schema")
            self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual(o["winner"], "A")
        self.assertEqual(o["shippable"], {"A": "yes", "B": "no"})
        self.assertEqual([x["order"] for x in o["orderings"]], ["AB","BA"])
        self.assertEqual(len(got), 2)
        def imgs(payload):
            return [base64.b64decode(p["image_url"]["url"].split(",")[1])
                    for p in payload["messages"][1]["content"] if p["type"] == "image_url"]
        self.assertEqual(imgs(got[0][2]), [self.a.read_bytes(), self.b.read_bytes(), self.a.read_bytes()])
        self.assertEqual(imgs(got[1][2]), [self.b.read_bytes(), self.a.read_bytes(), self.a.read_bytes()])
        self.assertEqual(got[0][:2], ("/v1/chat/completions","Bearer test-only-token"))
        self.assertEqual(got[0][2]["response_format"]["type"], "json_schema")
        self.assertIn("contrast", got[0][2]["messages"][1]["content"][0]["text"])

    def test_position_bias_abstains_without_erasing_agreed_readiness(self):
        with model_server([vote("left","yes","yes"), vote("left","yes","yes")]) as (u,_):
            o = json.loads(self.cli(u).stdout)
        self.assertEqual(o["winner"], "abstain")
        self.assertEqual(o["status"], "order_disagreement")
        self.assertEqual(o["shippable"], {"A":"yes","B":"yes"})

    def test_winner_is_independent_of_readiness(self):
        with model_server([vote("left","no","yes"),vote("right","yes","no")]) as (u,_):
            o = json.loads(self.cli(u).stdout)
        self.assertEqual(o["winner"],"A")
        self.assertEqual(o["shippable"],{"A":"no","B":"yes"})

    def test_invalid_one_order_is_not_silently_sufficient(self):
        with model_server(['{"winner":"left","winner":"right"}',vote()]) as (u,got):
            o = json.loads(self.cli(u).stdout)
        self.assertEqual(len(got),2)
        self.assertEqual(o["winner"],"abstain")
        self.assertEqual(o["status"],"model_error")
        self.assertIn("duplicate",o["orderings"][0]["error"])
        self.assertEqual(o["shippable"],{"A":"unknown","B":"unknown"})

    def test_remote_denied_and_no_redirects(self):
        denied=self.cli("https://example.com/v1/chat/completions")
        self.assertEqual(denied.returncode, 2)
        self.assertIn("Remote model endpoint disabled",denied.stderr)
        with model_server([307,307]) as (u,got):
            o=json.loads(self.cli(u).stdout)
        self.assertEqual(len(got),2)
        self.assertEqual(o["winner"],"abstain")
        self.assertEqual([z["error"] for z in o["orderings"]],["model HTTP 307","model HTTP 307"])

    def test_locked_label_hides_ground_truth_and_reports_match(self):
        ref=self.root/"locked.jsonl"
        row={"schema":"xenia-taste-v1","pair_id":"p0","task_id":"t0","product_class":"commerce",
             "state":"empty cart","a":{"path":"a.png","sha256":hashlib.sha256(self.a.read_bytes()).hexdigest()},
             "b":{"path":"b.png","sha256":hashlib.sha256(self.b.read_bytes()).hexdigest()},
             "winner":"a","ship_a":True,"ship_b":False,"reviewer_note":"SECRET GROUNDED ANSWER"}
        ref.write_text(json.dumps(row)+"\n")
        sha=hashlib.sha256(ref.read_bytes()).hexdigest()
        with model_server([vote(),vote("right","no","yes")]) as (u,got):
            o=json.loads(self.cli(u,"--reference-json",str(ref),"--reference-sha256",sha).stdout)
            rejected=self.cli(u,"--reference-json",str(ref),"--reference-sha256","0"*64)
        self.assertEqual(len(got),2)
        self.assertNotIn("SECRET GROUNDED ANSWER",json.dumps(got))
        self.assertEqual(o["reference"]["pair_id"],"p0")
        self.assertTrue(o["reference"]["assets_pinned"])
        self.assertIs(o["reference"]["winner_matches"],True)
        self.assertEqual(o["reference"]["shippable_matches"],{"A":True,"B":True})
        self.assertEqual(rejected.returncode,2)

if __name__ == "__main__":
    unittest.main()
